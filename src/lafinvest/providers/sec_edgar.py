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


def parse_sec_filing_uri(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    if parsed.scheme != "sec" or parsed.netloc != "filing":
        raise InvalidEvidenceReferenceError(
            "SEC filing URI must use sec://filing/{cik}/{accession_number}"
        )
    segments = [segment for segment in parsed.path.split("/") if segment]
    if len(segments) != 2:
        raise InvalidEvidenceReferenceError(
            "SEC filing URI must include CIK and accession number"
        )
    cik = normalize_cik(segments[0])
    accession_number = segments[1]
    if not _ACCESSION_PATTERN.fullmatch(accession_number):
        raise InvalidEvidenceReferenceError("Invalid SEC accession number")
    return cik, accession_number


@dataclass(frozen=True, slots=True)
class _CacheEntry:
    value: dict[str, Any]
    stored_at: float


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
            self._next_request_at = max(self._next_request_at, monotonic()) + self._interval


class SecEdgarClient:
    def __init__(
        self,
        *,
        user_agent: str,
        base_url: str = "https://data.sec.gov",
        timeout_seconds: float = 10.0,
        requests_per_second: float = 8.0,
        cache_ttl_seconds: float = 60.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not user_agent.strip() or "@" not in user_agent:
            raise ValueError("SEC user agent must identify an organization and contact email")
        if not 0 < requests_per_second <= 10:
            raise ValueError("SEC requests_per_second must be greater than 0 and at most 10")
        if cache_ttl_seconds < 0:
            raise ValueError("SEC cache_ttl_seconds must be non-negative")
        self._headers = {
            "User-Agent": user_agent,
            "Accept": "application/json",
            "Accept-Encoding": "gzip, deflate",
        }
        self._client = client or httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout_seconds,
        )
        self._owns_client = client is None
        self._rate_limiter = AsyncRateLimiter(requests_per_second)
        self._cache_ttl_seconds = cache_ttl_seconds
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

    async def _get_json(self, path: str) -> dict[str, Any]:
        lock = self._locks.setdefault(path, asyncio.Lock())
        async with lock:
            cached = self._cache.get(path)
            if cached is not None and monotonic() - cached.stored_at < self._cache_ttl_seconds:
                return cached.value

            await self._rate_limiter.wait()
            try:
                response = await self._client.get(path, headers=self._headers)
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 404:
                    raise EvidenceNotFoundError("SEC resource was not found") from exc
                raise EvidenceProviderUnavailableError(
                    f"SEC returned HTTP {exc.response.status_code}"
                ) from exc
            except httpx.HTTPError as exc:
                raise EvidenceProviderUnavailableError("SEC request failed") from exc

            payload = response.json()
            if not isinstance(payload, dict):
                raise EvidenceProviderUnavailableError("SEC returned an invalid JSON object")
            typed_payload = cast(dict[str, Any], payload)
            self._cache[path] = _CacheEntry(value=typed_payload, stored_at=monotonic())
            return typed_payload


class SecEdgarProvider:
    name = _SEC_PROVIDER_NAME

    def __init__(self, client: SecEdgarClient) -> None:
        self._client = client

    async def resolve(self, source: EvidenceSource) -> EvidenceSource:
        cik, accession_number = parse_sec_filing_uri(source.uri)
        submissions = await self._client.submissions(cik)
        filing = _find_recent_filing(submissions, accession_number)
        if filing is None:
            raise EvidenceNotFoundError(
                "Filing is not present in the recent SEC submissions payload"
            )

        snapshot = {
            "cik": cik,
            "accession_number": accession_number,
            "form": filing.get("form"),
            "filing_date": filing.get("filingDate"),
            "report_date": filing.get("reportDate"),
            "acceptance_datetime": filing.get("acceptanceDateTime"),
            "primary_document": filing.get("primaryDocument"),
        }
        canonical = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()
        acceptance_at = _parse_acceptance_datetime(filing.get("acceptanceDateTime"))
        if acceptance_at is None:
            raise EvidenceProviderUnavailableError(
                "SEC filing metadata did not include a usable acceptance time"
            )
        published_at = acceptance_at + _SEC_DISSEMINATION_SAFETY_LAG

        return replace(
            source,
            published_at=published_at,
            retrieved_at=datetime.now(UTC),
            metadata_hash=f"sha256:{hashlib.sha256(canonical).hexdigest()}",
            revision=accession_number,
            resolution_status=SourceResolutionStatus.RESOLVED,
            resolution_error=None,
            timestamp_basis=SourceTimestampBasis.SEC_ACCEPTANCE_ESTIMATE,
        )


def _find_recent_filing(
    submissions: Mapping[str, Any], accession_number: str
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
