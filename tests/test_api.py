from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unimplemented_checks_are_inconclusive(
    client: TestClient,
) -> None:
    created = client.post(
        "/v1/responses",
        json={
            "model": "lafinvest-verify-1",
            "input": "A사의 매출은 전년 대비 120% 증가했습니다.",
            "task": {
                "type": "financial_verification",
                "checks": [
                    "numeric_accuracy",
                    "citation_entailment",
                ],
                "policy": "strict",
                "as_of": "2026-07-26T00:00:00Z",
            },
            "metadata": {"report_id": "demo-001"},
        },
    )
    assert created.status_code == 201
    body = created.json()
    result = body["output"][0]
    assert result["status"] == "inconclusive"
    assert result["score"] is None
    assert result["basis"] == "input_only"
    assert set(result["unresolved_checks"]) == {
        "numeric_accuracy",
        "citation_entailment",
    }
    assert not any(item.get("category") == "numeric_range_error" for item in body["output"])

    fetched = client.get(f"/v1/responses/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_point_in_time_passes_with_published_source(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/responses",
        json={
            "input": "2025년 사업보고서를 기준으로 분석했습니다.",
            "task": {
                "checks": ["point_in_time"],
                "as_of": "2026-03-01T00:00:00Z",
            },
            "sources": [
                {
                    "id": "src_dart_001",
                    "provider": "open_dart",
                    "source_type": "regulatory_filing",
                    "authority": "primary",
                    "uri": "dart://202512310001",
                    "published_at": "2026-02-20T09:00:00+09:00",
                    "retrieved_at": "2026-02-20T10:00:00+09:00",
                }
            ],
        },
    )
    assert response.status_code == 201
    result = response.json()["output"][0]
    assert result["status"] == "passed"
    assert result["score"] == 1.0
    assert result["basis"] == "source_referenced"
    assert result["resolved_checks"] == ["point_in_time"]


def test_point_in_time_rejects_future_source(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/responses",
        json={
            "input": "2025년 말 당시의 분석입니다.",
            "task": {
                "checks": ["point_in_time"],
                "as_of": "2025-12-31T00:00:00Z",
            },
            "sources": [
                {
                    "id": "src_sec_001",
                    "provider": "sec_edgar",
                    "source_type": "regulatory_filing",
                    "authority": "primary",
                    "uri": "sec://0000000000/10-k/2026",
                    "published_at": "2026-01-29T21:00:00Z",
                    "content_hash": "sha256:abc123",
                    "snapshot_uri": ("customer://snapshots/sha256/abc123"),
                }
            ],
        },
    )
    assert response.status_code == 201
    body = response.json()
    result = body["output"][0]
    assert result["status"] == "failed"
    assert result["score"] == 0.0
    assert result["basis"] == "source_snapshot"
    assert any(item.get("category") == "future_information_detected" for item in body["output"])


def test_missing_publication_time_is_inconclusive(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/responses",
        json={
            "input": "고객 제공 보고서를 검증합니다.",
            "task": {
                "checks": ["point_in_time"],
                "as_of": "2026-07-26T00:00:00Z",
            },
            "sources": [
                {
                    "provider": "customer",
                    "source_type": "customer_document",
                    "authority": "customer",
                    "uri": "customer://annual-report",
                }
            ],
        },
    )
    result = response.json()["output"][0]
    assert result["status"] == "inconclusive"
    assert result["score"] is None
    assert result["unresolved_checks"] == ["point_in_time"]


def test_verification_resource_exposes_basis_and_sources(
    client: TestClient,
) -> None:
    created = client.post(
        "/v1/responses",
        json={
            "input": "시점 검증",
            "task": {
                "checks": ["point_in_time"],
                "as_of": "2026-07-26T00:00:00Z",
            },
            "sources": [
                {
                    "provider": "fred",
                    "source_type": "macro_data",
                    "authority": "primary",
                    "uri": "fred://GDP",
                    "published_at": "2026-06-01T00:00:00Z",
                }
            ],
        },
    )
    verification_id = created.json()["output"][0]["verification_id"]
    fetched = client.get(f"/v1/verifications/{verification_id}")
    assert fetched.status_code == 200
    body = fetched.json()
    assert body["engine"]["version"] == "baseline-0.4.0"
    assert body["basis"] == "source_referenced"
    assert body["sources"][0]["provider"] == "fred"


def test_unconfigured_sec_provider_is_explicitly_inconclusive(
    client: TestClient,
) -> None:
    response = client.post(
        "/v1/responses",
        json={
            "input": "SEC 공시 시점 검증",
            "task": {
                "checks": ["point_in_time"],
                "as_of": "2026-03-01T00:00:00Z",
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
    body = response.json()
    result = body["output"][0]
    assert result["status"] == "inconclusive"
    verification_id = result["verification_id"]

    verification = client.get(f"/v1/verifications/{verification_id}").json()
    source = verification["sources"][0]
    assert source["resolution_status"] == "unavailable"
    assert source["resolution_error"] == "provider_not_configured"
    assert any(
        finding["category"] == "evidence_resolution_failed" for finding in verification["findings"]
    )
