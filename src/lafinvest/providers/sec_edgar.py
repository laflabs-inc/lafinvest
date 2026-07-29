import asyncio
import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from time import monotonic
from typing import Any, cast
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx

from lafinvest.domain.models import (
    EvidenceSource,
    SourceResolutionStatus,
    SourceTimestampBasis,
)
from lafinvest.providers.base import (
    EvidenceNotFoundError,
    EvidenceProviderUnavailableError,
    InvalidEvidenceReferenceError,
)
from lafinvest.storage.snapshots import SnapshotReference, SnapshotStore

_SEC_PROVIDER_NAME = "sec_edgar"
_ACCESSION_PATTERN = re.compile(r"^\d{10}-\d{2}-\d{6}$")
_CIK_PATTERN = re.compile(r"^\d{1,10}$")
_NEW_YORK = ZoneInfo("America/New_York")
_SEC_DISSEMINATION_SAFETY_LAG = timedelta(minutes=3)


def normalize_cik(cik: str) -> str:
    stripped = cik.strip()
    if stripped.upper().startswith("CIK"):
        stripped = stripped[3:]
    if not _CIK_PATTERN.fullmatch(stripped):
        raise InvalidEvidenceReferenceError("CIK must contain 1 to 10 digits")
    return stripped.zfill(10)


def normalize_accession_number(accession_number: str) -> str:
    stripped = accession_number.strip()
    if not _ACCESSION_PATTERN.fullmatch(stripped):
        raise InvalidEvidenceReferenceError("Invalid SEC accession number")
    return stripped


def parse_sec_filing_uri(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    if parsed.scheme != "sec" or parsed.netloc != "filing":
        raise InvalidEvidenceReferenceError(
            "SEC filing URI must use sec://filing/{cik}/{accession_number}"
        )
    segments = [segment for segment in parsed.path.split("/") if segment]
    if len(segments) != 2:
        raise InvalidEvidenceReferenceError("SEC filing URI must include CIK and accession number")
    return normalize_cik(segments[0]), normalize_accession_number(segments[1])


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    value: dict[str, Any]
    stored_at: float


@dataclass(frozen=True, slots=True)
class DownloadedDocument:
    content: bytes
    media_type: str | None
    source_url: str


class AsyncRateLimiter:
    def __init__(self, requests_per_second: float) -> None:
        self._interval = 1.0 / requests_per_second
        self._next_request_at = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = monotonic()
            delay = self._next_request_at - now
            if delay > 0:
                await asyncio.sleep(delay)
            self._next_request_at = (
                max(
                    self._next_request_at,
                    monotonic(),
                )
                + self._interval
            )


class SecEdgarClient:
    def __init__(
        self,
        *,
        user_agent: str,
        base_url: str = "https://data.sec.gov",
        archives_base_url: str = "https://www.sec.gov",
        timeout_seconds: float = 10.0,
        requests_per_second: float = 8.0,
        cache_ttl_seconds: float = 60.0,
        max_snapshot_bytes: int = 100 * 1024 * 1024,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not user_agent.strip() or "@" not in user_agent:
            raise ValueError("SEC user agent must identify an organization and contact email")
        if not 0 < requests_per_second <= 10:
            raise ValueError("SEC requests_per_second must be greater than 0 and at most 10")
        if cache_ttl_seconds < 0:
            raise ValueError("SEC cache_ttl_seconds must be non-negative")
        if max_snapshot_bytes <= 0:
            raise ValueError("SEC max_snapshot_bytes must be greater than 0")
        self._json_headers = {
            "User-Agent": user_agent,
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }
        self._document_headers = {
            "User-Agent": user_agent,
            "Accept": "text/plain, text/html, application/xml, */*",
            "Accept-Encoding": "gzip, deflate",
        }
        self._client = client or httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout_seconds,
        )
        self._owns_client = client is None
        self._archives_base_url = archives_base_url.rstrip("/")
        self._rate_limiter = AsyncRateLimiter(requests_per_second)
        self._cache_ttl_seconds = cache_ttl_seconds
        self._max_snapshot_bytes = max_snapshot_bytes
        self._cache: dict[str, _CacheEntry] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def submissions(self, cik: str) -> dict[str, Any]:
        normalized = normalize_cik(cik)
        return await self._get_json(f"/submissions/CIK{normalized}.json")

    async def company_facts(self, cik: str) -> dict[str, Any]:
        normalized = normalize_cik(cik)
        return await self._get_json(f"/api/xbrl/companyfacts/CIK{normalized}.json")

    async def complete_submission(
        self,
        cik: str,
        accession_number: str,
    ) -> DownloadedDocument:
        normalized_cik = normalize_cik(cik)
        normalized_accession = normalize_accession_number(accession_number)
        archive_cik = str(int(normalized_cik))
        accession_path = normalized_accession.replace("-", "")
        url = (
            f"{self._archives_base_url}/Archives/edgar/data/"
            f"{archive_cik}/{accession_path}/{normalized_accession}.txt"
        )
        return await self._get_document(url)

    async def _get_json(self, path: str) -> dict[str, Any]:
        lock = self._locks.setdefault(path, asyncio.Lock())
        async with lock:
            cached = self._cache.get(path)
            if cached is not None and monotonic() - cached.stored_at < self._cache_ttl_seconds:
                return cached.value

            await self._rate_limiter.wait()
            try:
                response = await self._client.get(
                    path,
                    headers=self._json_headers,
                )
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                self._raise_http_error(exc)
            except httpx.HTTPError as exc:
                raise EvidenceProviderUnavailableError("SEC request failed") from exc

            payload = response.json()
            if not isinstance(payload, dict):
                raise EvidenceProviderUnavailableError("SEC returned an invalid JSON object")
            typed_payload = cast(dict[str, Any], payload)
            self._cache[path] = _CacheEntry(
                value=typed_payload,
                stored_at=monotonic(),
            )
            return typed_payload

    async def _get_document(self, url: str) -> DownloadedDocument:
        await self._rate_limiter.wait()
        try:
            async with self._client.stream(
                "GET",
                url,
                headers=self._document_headers,
            ) as response:
                response.raise_for_status()
                declared_size = _parse_content_length(response.headers.get("content-length"))
                if declared_size is not None and declared_size > self._max_snapshot_bytes:
                    raise EvidenceProviderUnavailableError(
                        "SEC filing exceeds the configured snapshot size limit"
                    )

                chunks: list[bytes] = []
                total_size = 0
                async for chunk in response.aiter_bytes():
                    total_size += len(chunk)
                    if total_size > self._max_snapshot_bytes:
                        raise EvidenceProviderUnavailableError(
                            "SEC filing exceeds the configured snapshot size limit"
                        )
                    chunks.append(chunk)

                media_type = _normalize_media_type(response.headers.get("content-type"))
                return DownloadedDocument(
                    content=b"".join(chunks),
                    media_type=media_type,
                    source_url=str(response.url),
                )
        except EvidenceProviderUnavailableError:
            raise
        except httpx.HTTPStatusError as exc:
            self._raise_http_error(exc)
        except httpx.HTTPError as exc:
            raise EvidenceProviderUnavailableError("SEC filing download failed") from exc
        raise AssertionError("unreachable")

    @staticmethod
    def _raise_http_error(exc: httpx.HTTPStatusError) -> None:
        if exc.response.status_code == 404:
            raise EvidenceNotFoundError("SEC resource was not found") from exc
        raise EvidenceProviderUnavailableError(
            f"SEC returned HTTP {exc.response.status_code}"
        ) from exc


class SecEdgarProvider:
    name = _SEC_PROVIDER_NAME

    def __init__(
        self,
        client: SecEdgarClient,
        snapshot_store: SnapshotStore,
    ) -> None:
        self._client = client
        self._snapshot_store = snapshot_store
        self._snapshot_cache: dict[str, SnapshotReference] = {}
        self._snapshot_locks: dict[str, asyncio.Lock] = {}

    async def resolve(self, source: EvidenceSource) -> EvidenceSource:
        cik, accession_number = parse_sec_filing_uri(source.uri)
        submissions = await self._client.submissions(cik)
        filing = _find_recent_filing(submissions, accession_number)
        if filing is None:
            raise EvidenceNotFoundError(
                "Filing is not present in the recent SEC submissions payload"
            )

        snapshot_metadata = {
            "cik": cik,
            "accession_number": accession_number,
            "form": filing.get("form"),
            "filing_date": filing.get("filingDate"),
            "report_date": filing.get("reportDate"),
            "acceptance_datetime": filing.get("acceptanceDateTime"),
            "primary_document": filing.get("primaryDocument"),
        }
        canonical = json.dumps(
            snapshot_metadata,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
        acceptance_at = _parse_acceptance_datetime(filing.get("acceptanceDateTime"))
        if acceptance_at is None:
            raise EvidenceProviderUnavailableError(
                "SEC filing metadata did not include a usable acceptance time"
            )
        published_at = acceptance_at + _SEC_DISSEMINATION_SAFETY_LAG
        snapshot = await self._snapshot(cik, accession_number)

        return replace(
            source,
            published_at=published_at,
            retrieved_at=datetime.now(UTC),
            content_hash=snapshot.content_hash,
            metadata_hash=(f"sha256:{hashlib.sha256(canonical).hexdigest()}"),
            revision=accession_number,
            snapshot_uri=snapshot.uri,
            snapshot_type="sec_complete_submission",
            content_type=snapshot.media_type,
            content_size_bytes=snapshot.size_bytes,
            resolution_status=SourceResolutionStatus.RESOLVED,
            resolution_error=None,
            timestamp_basis=(SourceTimestampBasis.SEC_ACCEPTANCE_ESTIMATE),
        )

    async def _snapshot(
        self,
        cik: str,
        accession_number: str,
    ) -> SnapshotReference:
        key = f"{cik}:{accession_number}"
        cached = self._snapshot_cache.get(key)
        if cached is not None:
            return cached

        lock = self._snapshot_locks.setdefault(key, asyncio.Lock())
        async with lock:
            cached = self._snapshot_cache.get(key)
            if cached is not None:
                return cached

            downloaded = await self._client.complete_submission(
                cik,
                accession_number,
            )
            try:
                reference = await self._snapshot_store.put(
                    downloaded.content,
                    media_type=downloaded.media_type,
                )
            except OSError as exc:
                raise EvidenceProviderUnavailableError("Snapshot storage failed") from exc
            self._snapshot_cache[key] = reference
            return reference


def _find_recent_filing(
    submissions: Mapping[str, Any],
    accession_number: str,
) -> dict[str, Any] | None:
    filings = submissions.get("filings")
    if not isinstance(filings, Mapping):
        raise EvidenceProviderUnavailableError("SEC submissions payload has no filings object")
    recent = filings.get("recent")
    if not isinstance(recent, Mapping):
        raise EvidenceProviderUnavailableError("SEC submissions payload has no recent filings")

    accessions = recent.get("accessionNumber")
    if not isinstance(accessions, list):
        raise EvidenceProviderUnavailableError("SEC recent filings have no accession numbers")
    try:
        index = accessions.index(accession_number)
    except ValueError:
        return None

    filing: dict[str, Any] = {}
    for key, values in recent.items():
        if isinstance(values, list) and index < len(values):
            filing[str(key)] = values[index]
    return filing


def _parse_acceptance_datetime(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    text = value.strip()
    if text.isdigit() and len(text) == 14:
        parsed = datetime.strptime(text, "%Y%m%d%H%M%S")
        return parsed.replace(tzinfo=_NEW_YORK).astimezone(UTC)
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=_NEW_YORK)
    return parsed.astimezone(UTC)


def _parse_content_length(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed >= 0 else None


def _normalize_media_type(value: str | None) -> str | None:
    if value is None:
        return None
    media_type = value.split(";", 1)[0].strip().lower()
    return media_type or None
