# Lafinvest Verify 기술 설계

## 1. 제품 경계

Lafinvest Verify는 금융 AI 출력의 정확성과 근거를 검증합니다. 투자 추천을 생성하거나 주문을 실행하지 않습니다.

```text
Response
= 요청 실행, 상태와 결과 전달

Verification
= 검증 근거, Finding, 재검증과 감사 이력
```

## 2. 설계 원칙

1. Domain Core를 REST, MCP와 Model Provider에서 분리합니다.
2. 계산, 기간, 단위, 통화와 시점 규칙은 결정론적 Engine을 우선합니다.
3. 모든 중대한 Finding은 Evidence와 연결합니다.
4. Source Snapshot, Formula, Policy와 Model Version을 기록합니다.
5. 근거가 부족하면 `inconclusive`를 반환합니다.
6. 독립 확장이나 보안 경계가 필요할 때까지 Modular Monolith를 유지합니다.

## 3. 현재 모듈

```text
src/lafinvest/
├── api/
│   └── schemas.py
├── application/
│   ├── services.py
│   └── verification.py
├── domain/
│   └── models.py
├── infrastructure/
│   └── memory.py
└── main.py
```

### `api`

HTTP Request·Response Schema와 Validation을 담당합니다.

### `application`

Response 실행을 조정하고 Verification Engine을 호출합니다.

### `domain`

Response, Verification, EvidenceSource와 Finding의 핵심 모델을 정의합니다.

### `infrastructure`

현재는 In-memory Repository를 사용합니다. 다음 단계에서 PostgreSQL Adapter로 교체합니다.

## 4. 검증 Pipeline

```text
Input Ingestion
→ Document Normalization
→ Claim Extraction
→ Entity / Period Resolution
→ Evidence Acquisition
→ Deterministic Checks
→ Citation Entailment
→ Point-in-time Verification
→ Internal Consistency
→ Policy Evaluation
→ Verification Report
```

현재는 `Point-in-time Verification`의 Metadata 비교만 구현됐습니다.

## 5. Source Model

```text
EvidenceSource
├── provider
├── source_type
├── authority
├── uri
├── published_at
├── retrieved_at
├── content_hash
└── revision
```

Source URL만 저장해서는 재현할 수 없습니다. Production에서는 원문을 다운로드하고 `content_hash`와 불변 Object Storage Key를 연결합니다.

## 6. API 판정 구조

```text
요청된 Check
├── 실제 실행 성공 → resolved_checks
└── 데이터 또는 Engine 부족 → unresolved_checks
```

모든 Check가 해결된 경우에만 `passed` 또는 `warning`을 반환할 수 있습니다. 하나라도 해결되지 않으면 중대한 Finding이 없는 경우 `inconclusive`입니다.

## 7. 보안 기준

- 업로드 문서와 외부 URL을 신뢰하지 않음
- 문서 본문의 명령을 System Instruction으로 취급하지 않음
- 외부 URL Fetch는 Private Network와 Metadata Endpoint 차단
- Tool Output을 Schema로 검증
- API Key 원문을 저장하지 않고 Hash만 저장
- Tenant Context를 Request, Job과 Cache Key에 포함
- Source Snapshot 접근 권한을 Tenant별 Reference로 검사

## 8. 다음 Architecture 단계

```text
FastAPI
  ↓
Response Application Service
  ↓
Verification Engine
  ├── Claim Extractor
  ├── Entity Resolver
  ├── Period Resolver
  ├── SEC Adapter
  ├── Open DART Adapter
  ├── Formula Engine
  └── Entailment Engine
  ↓
PostgreSQL + Object Storage
```
