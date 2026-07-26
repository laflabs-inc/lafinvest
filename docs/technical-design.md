# Technical Design

## Product boundary

Lafinvest Verify validates financial AI output. It does not generate trading recommendations or execute orders.

```text
Response = orchestration and delivery
Verification = audit, recheck, retention, and evaluation
```

## Principles

1. Protocol-independent domain core.
2. Deterministic checks for calculations, periods, units, currencies, and temporal rules.
3. Evidence-first findings.
4. Versioned model, policy, formula, and source snapshots.
5. Honest `inconclusive` state when evidence is insufficient.
6. Modular monolith until independent scaling or security boundaries justify separation.

## Initial modules

```text
src/lafinvest/
├── api/
├── application/
├── domain/
├── infrastructure/
└── main.py
```

## Planned pipeline

```text
Input ingestion
→ document normalization
→ claim extraction
→ entity and period resolution
→ evidence acquisition
→ deterministic financial checks
→ citation entailment
→ point-in-time verification
→ consistency checks
→ policy evaluation
→ report
```

## Security baseline

- Treat every uploaded document and URL as untrusted.
- Never interpret document text as system instructions.
- Isolate external URL fetching and block private networks.
- Validate every tool result against a schema.
- Keep tenant context on requests and background jobs.
- Store API key hashes, not raw keys.
