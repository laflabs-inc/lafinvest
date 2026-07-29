import asyncio
import hashlib

import httpx
import pytest

from lafinvest.domain.models import (
    EvidenceSource,
    SourceAuthority,
    SourceResolutionStatus,
    SourceType,
)
from lafinvest.providers.base import EvidenceProviderUnavailableError
from lafinvest.providers.sec_edgar import (
    SecEdgarClient,
    SecEdgarProvider,
    normalize_cik,
    parse_sec_filing_uri,
)
from lafinvest.storage.snapshots import InMemoryContentAddressedStore

SUBMISSIONS_PAYLOAD = {
    "cik": "320193",
    "name": "Example Corp",
    "filings": {
        "recent": {
            "accessionNumber": ["0000320193-26-000001"],
            "filingDate": ["2026-02-20"],
            "reportDate": ["2025-12-31"],
            "acceptanceDateTime": ["20260220143000"],
            "form": ["10-K"],
            "primaryDocument": ["example-20251231.htm"],
        }
    },
}
COMPLETE_SUBMISSION = b"<SEC-DOCUMENT>example filing</SEC-DOCUMENT>"


def test_normalize_cik_and_parse_uri() -> None:
    assert normalize_cik("320193") == "0000320193"
    assert parse_sec_filing_uri("sec://filing/320193/0000320193-26-000001") == (
        "0000320193",
        "0000320193-26-000001",
    )


@pytest.mark.parametrize("user_agent", ["", "LafinvestBot"])
def test_sec_client_requires_contactable_user_agent(
    user_agent: str,
) -> None:
    with pytest.raises(ValueError):
        SecEdgarClient(user_agent=user_agent)


@pytest.mark.parametrize("requests_per_second", [0, -1, 10.1])
def test_sec_client_rejects_unsafe_rate_limits(
    requests_per_second: float,
) -> None:
    with pytest.raises(ValueError):
        SecEdgarClient(
            user_agent="LafLabs test@example.com",
            requests_per_second=requests_per_second,
        )


def test_sec_provider_snapshots_complete_submission_and_uses_cache() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        assert request.headers["user-agent"] == ("LafLabs test@example.com")
        if request.url.host == "data.sec.gov":
            return httpx.Response(
                200,
                json=SUBMISSIONS_PAYLOAD,
            )
        assert request.url.path.endswith("/000032019326000001/0000320193-26-000001.txt")
        return httpx.Response(
            200,
            content=COMPLETE_SUBMISSION,
            headers={"content-type": "text/plain; charset=utf-8"},
        )

    async def run() -> None:
        http_client = httpx.AsyncClient(
            base_url="https://data.sec.gov",
            transport=httpx.MockTransport(handler),
        )
        client = SecEdgarClient(
            user_agent="LafLabs test@example.com",
            client=http_client,
            cache_ttl_seconds=60,
        )
        store = InMemoryContentAddressedStore()
        provider = SecEdgarProvider(client, store)
        source = EvidenceSource(
            id="src_sec_001",
            provider="sec_edgar",
            source_type=SourceType.REGULATORY_FILING,
            authority=SourceAuthority.PRIMARY,
            uri="sec://filing/320193/0000320193-26-000001",
        )

        first = await provider.resolve(source)
        second = await provider.resolve(source)

        digest = hashlib.sha256(COMPLETE_SUBMISSION).hexdigest()
        assert first.resolution_status is (SourceResolutionStatus.RESOLVED)
        assert first.revision == "0000320193-26-000001"
        assert first.published_at is not None
        assert first.published_at.isoformat() == ("2026-02-20T19:33:00+00:00")
        assert first.content_hash == f"sha256:{digest}"
        assert first.snapshot_uri == f"snapshot://sha256/{digest}"
        assert first.snapshot_type == "sec_complete_submission"
        assert first.content_type == "text/plain"
        assert first.content_size_bytes == len(COMPLETE_SUBMISSION)
        assert first.metadata_hash is not None
        assert second.content_hash == first.content_hash
        assert store.objects[first.content_hash] == COMPLETE_SUBMISSION
        assert len(requests) == 2
        await http_client.aclose()

    asyncio.run(run())


def test_sec_client_rejects_oversized_snapshot() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"123456",
            headers={"content-length": "6"},
        )

    async def run() -> None:
        http_client = httpx.AsyncClient(
            base_url="https://data.sec.gov",
            transport=httpx.MockTransport(handler),
        )
        client = SecEdgarClient(
            user_agent="LafLabs test@example.com",
            client=http_client,
            max_snapshot_bytes=5,
        )
        with pytest.raises(EvidenceProviderUnavailableError):
            await client.complete_submission(
                "320193",
                "0000320193-26-000001",
            )
        await http_client.aclose()

    asyncio.run(run())
