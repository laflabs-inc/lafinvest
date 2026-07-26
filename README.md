# Lafinvest Verify

Lafinvest Verify는 금융 AI가 생성한 분석의 **수치, 기간, 인용 근거, 정보 공개 시점과 내부 일관성**을 검증하기 위한 API 인프라입니다.

> Lafinvest Verify는 투자자문, 종목 추천 또는 주문 실행 서비스가 아닙니다. 검증 가능한 근거가 부족하면 성공으로 간주하지 않고 `inconclusive`를 반환합니다.

## 현재 구현 상태

현재 버전은 제품의 API 계약과 도메인 경계를 검증하기 위한 기초 구현입니다.

| 검증 항목 | 현재 상태 | 검증 근거 |
|---|---|---|
| `point_in_time` | 부분 지원 | 요청의 `as_of`와 Source의 `published_at` 비교 |
| `numeric_accuracy` | 미지원 | SEC/DART Fact 및 Formula Engine 필요 |
| `period_consistency` | 미지원 | Fiscal Period Resolver 필요 |
| `citation_entailment` | 미지원 | 원문 Snapshot 및 Entailment Engine 필요 |
| `claims` | 미지원 | Claim Extraction Engine 필요 |
| `internal_consistency` | 미지원 | Claim Graph 필요 |

기존의 “백분율이 -100%~100% 밖이면 오류”라는 임시 규칙은 제거했습니다. 성장률, 수익률과 일부 재무 비율은 100%를 초과하거나 -100% 미만일 수 있으므로, 문맥과 공식 원천 데이터 없이 오류로 판정하면 안 됩니다.

## 검증 데이터 우선순위

1. **규제기관 원문** — SEC EDGAR, Open DART
2. **기업 공식 원문** — 기업 IR 공시, 실적발표 자료
3. **공식 거시경제 데이터** — FRED, ALFRED
4. **고객 제공 자료** — 내부 보고서, 자체 데이터베이스
5. **제3자 데이터** — 뉴스, Consensus, 시장 데이터는 보조 근거로 사용

시장 가격 데이터는 라이선스와 시점 정합성 문제가 있으므로 공식 Provider 계약 전까지 검증의 기본 원천으로 사용하지 않습니다.

자세한 내용은 [검증 데이터 설계](docs/data-sources.md)와 [검증 판정 정책](docs/verification-policy.md)을 참고하세요.

## 핵심 구조

- Responses 스타일의 `POST /v1/responses`
- 영속 가능한 `Verification` 도메인 리소스
- 검증 근거 수준을 나타내는 `basis`
- 완료된 검사와 미완료 검사를 분리하는 `resolved_checks`, `unresolved_checks`
- 근거 부족 시 `score: null`과 `inconclusive` 반환
- FastAPI 기반 Modular Monolith
- 현재는 In-memory Repository 사용

```text
HTTP / SDK / MCP Adapter
          │
          ▼
   Responses API
          │
          ▼
Response Orchestrator
          │
          ├── Verification Engine
          ├── Evidence Provider
          ├── Deterministic Calculator
          └── Repository Port
```

## 빠른 시작

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
uvicorn lafinvest.main:app --reload
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn lafinvest.main:app --reload
```

## 요청 예시

```bash
curl -X POST http://localhost:8000/v1/responses \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "lafinvest-verify-1",
    "input": "2025년 말 당시 공개된 자료만 사용한 분석입니다.",
    "task": {
      "type": "financial_verification",
      "checks": ["point_in_time"],
      "policy": "strict",
      "as_of": "2025-12-31T00:00:00Z"
    },
    "sources": [
      {
        "id": "src_sec_001",
        "provider": "sec_edgar",
        "source_type": "regulatory_filing",
        "authority": "primary",
        "uri": "sec://0000000000/10-k/2026",
        "published_at": "2026-01-29T21:00:00Z",
        "content_hash": "sha256:abc123"
      }
    ]
  }'
```

위 요청은 분석 기준일 이후 공개된 Source를 포함하므로 `future_information_detected`로 실패합니다.

## 검증 근거 수준

| `basis` | 의미 |
|---|---|
| `input_only` | 원천 자료 없이 입력 텍스트만 전달됨 |
| `source_referenced` | Source URI와 Metadata는 있으나 원문 Snapshot이 고정되지 않음 |
| `source_snapshot` | 모든 Source에 Content Hash가 있어 동일 원문을 재현할 수 있음 |

Production 금융 검증에서는 `source_snapshot`을 목표로 합니다.

## API

```text
POST /v1/responses
GET  /v1/responses/{response_id}
GET  /v1/verifications/{verification_id}
GET  /v1/models
GET  /healthz
```

## 개발 명령어

```bash
make install
make run
make check
```

## 문서

- [기술 설계](docs/technical-design.md)
- [검증 데이터 설계](docs/data-sources.md)
- [검증 판정 정책](docs/verification-policy.md)
- [성능 및 비용 최적화](docs/optimization.md)
- [로드맵](docs/roadmap.md)
- [ADR-0001: Responses API](docs/adr/0001-responses-api.md)

Copyright © LafLabs Inc. All rights reserved.
