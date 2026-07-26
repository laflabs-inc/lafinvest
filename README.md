# Lafinvest Verify

Lafinvest Verify는 금융 AI가 생성한 분석의 **수치, 기간, 인용 근거, 정보 공개 시점과 내부 일관성**을 검증하기 위한 API 인프라입니다.

> 투자자문, 종목 추천 또는 주문 실행 서비스가 아닙니다. 검증 가능한 근거가 부족하면 성공으로 처리하지 않고 `inconclusive`를 반환합니다.

## 현재 구현 상태

| 영역 | 상태 | 근거 |
|---|---|---|
| Responses 스타일 API | 지원 | `POST /v1/responses` |
| `point_in_time` | 지원 | `as_of`와 Source 공개 시점 비교 |
| SEC Filing Metadata 보강 | 지원 | SEC Submissions API의 CIK·Accession Metadata |
| SEC Filing 원문 Snapshot | 지원 | Complete Submission Text의 SHA-256 Content-addressed Snapshot |
| SEC Company Facts 조회 Client | 기반 구현 | 수치 정규화·Formula 연결 전 |
| 수치 정확도 | 미지원 | XBRL Fact Mapper와 Formula Engine 필요 |
| 기간 일관성 | 미지원 | Fiscal Period Resolver 필요 |
| 인용 적합성 | 미지원 | Citation Locator와 Entailment Engine 필요 |

SEC Adapter는 `sec://filing/{cik}/{accession_number}` Source를 공식 Metadata로 확인한 뒤 Complete Submission Text를 Snapshot Store에 저장합니다. 결과에는 `metadata_hash`, `content_hash`, `snapshot_uri`와 Snapshot 크기가 포함됩니다.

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

## SEC EDGAR 설정

SEC는 자동화 요청에 조직명과 연락 가능한 이메일이 포함된 `User-Agent`를 요구합니다.

```env
LAFINVEST_SEC_USER_AGENT=LafLabs Inc. engineering@example.com
LAFINVEST_SEC_REQUESTS_PER_SECOND=8
LAFINVEST_SEC_CACHE_TTL_SECONDS=60
LAFINVEST_SEC_MAX_SNAPSHOT_BYTES=104857600
LAFINVEST_SNAPSHOT_DIRECTORY=.lafinvest/snapshots
```

연락처가 설정되지 않으면 SEC Provider는 비활성화되며, SEC Source 요청은 `provider_not_configured`와 함께 `inconclusive`로 처리됩니다.

Local Snapshot Directory는 개발 환경용입니다. Production에서는 S3-compatible Object Storage Adapter를 사용해야 합니다.

## 요청 예시

```bash
curl -X POST http://localhost:8000/v1/responses \
  -H 'Content-Type: application/json' \
  -d '{
    "model": "lafinvest-verify-1",
    "input": "해당 10-K가 분석 기준일 전에 공개되었는지 검증해줘.",
    "task": {
      "type": "financial_verification",
      "checks": ["point_in_time"],
      "policy": "standard",
      "as_of": "2026-03-01T00:00:00Z"
    },
    "sources": [
      {
        "provider": "sec_edgar",
        "source_type": "regulatory_filing",
        "authority": "primary",
        "uri": "sec://filing/320193/0000320193-26-000001"
      }
    ]
  }'
```

## SEC 시점 처리의 한계

SEC는 Filing의 정확한 웹 공개 시각을 제공하지 않습니다. Lafinvest는 `acceptanceDateTime`을 미국 동부 시간으로 해석한 뒤 3분의 안전 여유를 더해 `published_at` 추정값을 생성합니다.

- `standard`: 추정값 사용을 `info` Finding으로 기록하고 검사를 완료합니다.
- `strict`: 추정값 사용을 `low` Finding으로 기록하여 `warning`을 반환합니다.
- Acceptance Time이 없으면 시점 검증을 완료하지 않고 `inconclusive`를 반환합니다.

## 검증 근거 수준

| `basis` | 의미 |
|---|---|
| `input_only` | 원천 자료 없이 입력 텍스트만 존재 |
| `source_referenced` | Source Metadata 또는 URI는 있으나 원문 Snapshot이 고정되지 않음 |
| `source_snapshot` | 모든 Source 원문에 `content_hash`가 있고 Snapshot URI가 존재 |

`metadata_hash`는 Provider Metadata의 재현성을 위한 값이며 원문 `content_hash`를 대체하지 않습니다.

## API

```text
POST /v1/responses
GET  /v1/responses/{response_id}
GET  /v1/verifications/{verification_id}
GET  /v1/models
GET  /healthz
```

## 문서

- [기술 설계](docs/technical-design.md)
- [검증 데이터 설계](docs/data-sources.md)
- [검증 판정 정책](docs/verification-policy.md)
- [성능 및 비용 최적화](docs/optimization.md)
- [개발 로드맵](docs/roadmap.md)
- [ADR-0001: Responses API](docs/adr/0001-responses-api.md)
- [ADR-0002: SEC Evidence Provider](docs/adr/0002-sec-evidence-provider.md)
- [ADR-0003: Content-addressed Snapshot](docs/adr/0003-content-addressed-snapshots.md)

Copyright © LafLabs Inc. All rights reserved.
