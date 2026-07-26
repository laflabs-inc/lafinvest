from fastapi.testclient import TestClient


def test_health(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_and_retrieve_response(client: TestClient) -> None:
    created = client.post(
        "/v1/responses",
        json={
            "model": "lafinvest-verify-1",
            "input": "Company A reports a 120% operating margin.",
            "task": {
                "type": "financial_verification",
                "checks": ["numeric_accuracy", "citation_entailment"],
                "policy": "strict",
            },
            "metadata": {"report_id": "demo-001"},
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "completed"
    assert body["output"][0]["status"] == "failed"
    assert any(item.get("category") == "numeric_range_error" for item in body["output"])

    fetched = client.get(f"/v1/responses/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == body["id"]


def test_missing_sources_are_inconclusive(client: TestClient) -> None:
    response = client.post(
        "/v1/responses",
        json={
            "input": "Revenue increased by 10% year over year.",
            "task": {
                "type": "financial_verification",
                "checks": ["citation_entailment"],
            },
        },
    )
    assert response.status_code == 201
    assert response.json()["output"][0]["status"] == "inconclusive"


def test_verification_resource(client: TestClient) -> None:
    created = client.post(
        "/v1/responses",
        json={
            "input": "Revenue increased by 10%.",
            "sources": ["customer://annual-report"],
            "task": {"checks": ["numeric_accuracy"]},
        },
    )
    verification_id = created.json()["output"][0]["verification_id"]
    fetched = client.get(f"/v1/verifications/{verification_id}")
    assert fetched.status_code == 200
    assert fetched.json()["engine"]["version"] == "baseline-0.1.0"
