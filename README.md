# Lafinvest Verify

Financial AI verification infrastructure for checking numeric claims, citations, time validity, and internal consistency.

> Lafinvest Verify does not provide investment advice or execute trades. It verifies financial AI output and returns evidence-backed findings.

## Foundation

- Responses-inspired `POST /v1/responses`
- Durable `Verification` domain resource
- FastAPI modular-monolith foundation
- Deterministic baseline verification engine
- In-memory repositories for local development
- Structured errors and typed schemas
- Tests, linting, type checking, Docker, and CI

The baseline engine is intentionally limited. SEC/DART retrieval, deterministic financial formulas, PostgreSQL persistence, files, streaming, webhooks, SDKs, and MCP are planned next.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn lafinvest.main:app --reload
```

```bash
curl -X POST http://localhost:8000/v1/responses \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "lafinvest-verify-1",
    "input": "Company A has a 120% operating margin.",
    "task": {
      "type": "financial_verification",
      "checks": ["numeric_accuracy", "citation_entailment"],
      "policy": "strict"
    }
  }'
```

## API

```text
POST /v1/responses
GET  /v1/responses/{response_id}
GET  /v1/verifications/{verification_id}
GET  /v1/models
GET  /healthz
```

## Architecture

```text
HTTP / SDK / MCP adapter
          │
          ▼
   Responses API
          │
          ▼
Response orchestration
          │
          ├── Verification engine
          ├── Evidence providers
          ├── Deterministic calculators
          └── Repository ports
```

The canonical execution interface is the Responses API. `Verification` remains a separate domain resource for rechecks, audit trails, batches, evals, and retention.

See [Technical Design](docs/technical-design.md), [Roadmap](docs/roadmap.md), and [ADR-0001](docs/adr/0001-responses-api.md).

Copyright © LafLabs Inc. All rights reserved.
