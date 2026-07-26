# ADR-0001: Responses-style canonical execution API

- Status: Accepted
- Date: 2026-07-26

## Context

Financial verification may include text, files, source retrieval, deterministic calculations, model calls, streaming, and background processing. Separate endpoints for every capability would fragment the developer experience.

## Decision

Use `POST /v1/responses` as the canonical public execution interface while persisting the result as a separate `Verification` domain resource.

```text
Response
├── execution status
├── output items
├── usage
└── verification reference

Verification
├── claims
├── findings
├── evidence
├── calculation traces
├── engine versions
└── audit history
```

The API is inspired by modern Responses APIs but is not advertised as wire-compatible with OpenAI.

## Guardrails

- Add only parameters with a concrete Lafinvest use case.
- Keep domain models independent from model-provider schemas.
- Treat MCP as an adapter over the canonical application service.
