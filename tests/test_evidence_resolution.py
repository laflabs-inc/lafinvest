import asyncio

import httpx
from fastapi.testclient import TestClient

from lafinvest.application.services import ResponseService
from lafinvest.infrastructure.memory import (
    InMemoryResponseRepository,
    InMemoryVerificationRepository,
)
from lafinvest.main import create_app
from lafinvest.providers.registry import EvidenceResolver
from lafinvest.providers.sec_edgar import (
    SecEdgarClient,
    SecEdgarProvider,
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


def test_sec_reference_is_snapshotted_before_verification() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "data.sec.gov":
            return httpx.Response(
                200,
                json=SUBMISSIONS_PAYLOAD,
            )
        return httpx.Response(
            200,
            content=COMPLETE_SUBMISSION,
            headers={"content-type": "text/plain"},
        )

    http_client = httpx.AsyncClient(
        base_url="https://data.sec.gov",
        transport=httpx.MockTransport(handler),
    )
    sec_client = SecEdgarClient(
        user_agent="LafLabs test@example.com",
        client=http_client,
    )
    service = ResponseService(
        InMemoryResponseRepository(),
        InMemoryVerificationRepository(),
        evidence_resolver=EvidenceResolver(
            (
                SecEdgarProvider(
                    sec_client,
                    InMemoryContentAddressedStore(),
                ),
            )
        ),
    )

    with TestClient(create_app(response_service=service)) as client:
        created = client.post(
            "/v1/responses",
            json={
                "input": "SEC 10-K 공개 시점 검증",
                "task": {
                    "checks": ["point_in_time"],
                    "policy": "standard",
                    "as_of": "2026-02-21T00:00:00Z",
                },
                "sources": [
                    {
                        "provider": "sec_edgar",
                        "source_type": "regulatory_filing",
                        "authority": "primary",
                        "uri": ("sec://filing/320193/0000320193-26-000001"),
                    }
                ],
            },
        )
        assert created.status_code == 201
        result = created.json()["output"][0]
        assert result["status"] == "passed"
        assert result["basis"] == "source_snapshot"
        assert result["resolved_checks"] == ["point_in_time"]

        verification = client.get(f"/v1/verifications/{result['verification_id']}").json()
        source = verification["sources"][0]
        assert source["resolution_status"] == "resolved"
        assert source["timestamp_basis"] == ("sec_acceptance_estimate")
        assert source["content_hash"].startswith("sha256:")
        assert source["snapshot_uri"].startswith("snapshot://sha256/")
        assert source["snapshot_type"] == ("sec_complete_submission")
        assert source["metadata_hash"].startswith("sha256:")
        assert any(
            finding["category"] == "estimated_publication_time"
            for finding in verification["findings"]
        )

    asyncio.run(http_client.aclose())
