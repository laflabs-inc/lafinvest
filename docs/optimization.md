# 성능 및 비용 최적화 설계

## 1. 최적화 원칙

Lafinvest Verify는 모든 작업을 LLM에 맡기지 않습니다.

```text
결정론적으로 처리 가능한 작업
→ 코드, Parser, Formula Engine

언어적 이해가 필요한 작업
→ 제한된 LLM 호출
```

정확성, 비용과 재현성을 동시에 개선하기 위한 기본 원칙입니다.

## 2. Pipeline Short-circuit

비싼 단계는 필요한 경우에만 실행합니다.

```text
입력 검증 실패
→ 즉시 종료

Source 없음
→ Source 기반 Check를 inconclusive 처리
→ Retrieval·LLM 호출 생략

Entity 또는 기간 확인 실패
→ 계산·Entailment 생략

결정론적 수치 오류 확인
→ Semantic 재판정 없이 Finding 생성
```

## 3. Source 수집 최적화

### SEC

- 초기 Backfill: nightly Bulk ZIP
- 신규 데이터: `submissions`, `companyfacts` 증분 API
- Filing 원문: 필요한 Accession만 지연 다운로드

### Open DART

- 공시 목록을 증분 Polling
- 동일 접수번호와 Revision은 중복 다운로드하지 않음
- 원문 XML을 Content Hash 기준으로 저장

### Cache Key

```text
provider
+ entity_id
+ document_id
+ revision
+ content_hash
```

시간 기반 Cache만 사용하면 정정 공시를 놓칠 수 있으므로 Revision과 Content Hash를 포함합니다.

## 4. Content-addressed Storage

같은 원문은 한 번만 저장합니다.

```text
sha256(document bytes)
→ Object Storage Key
```

장점:

- 중복 저장 제거
- 원문 무결성 검증
- Verification 재현
- Tenant 간 물리적 중복 절감

접근 권한은 Content Hash가 아니라 Tenant별 Reference에서 관리합니다.

## 5. Claim 처리 최적화

- 문서 전체를 매번 LLM에 전달하지 않음
- Table, Paragraph와 Footnote 구조 보존
- 숫자·단위·기간 후보는 Parser로 먼저 추출
- 의미가 같은 Claim은 Canonical Key로 Deduplicate
- 같은 Claim과 같은 Source Snapshot 조합은 결과 Cache

예시 Cache Key:

```text
claim_hash
+ source_snapshot_hash
+ check_type
+ engine_version
+ policy_version
```

## 6. Model Routing

| 작업 | 권장 처리 방식 |
|---|---|
| 숫자 추출 | Parser / 작은 모델 |
| Entity 후보 추출 | Rule + 작은 모델 |
| 계산 | Formula Engine |
| 기간 비교 | Period Engine |
| Citation Entailment | 고성능 모델 또는 전문 분류기 |
| 최종 설명 | 일반 생성 모델 |

고성능 모델은 Citation Entailment처럼 언어 이해가 필요한 단계에만 사용합니다.

## 7. 동시성 및 장애 격리

- Provider별 Concurrency Limit
- Timeout과 Circuit Breaker
- Exponential Backoff와 Jitter
- 같은 Source 요청의 Single-flight
- Provider 실패 시 무조건 다른 저품질 Source로 대체하지 않음
- 근거가 부족하면 `inconclusive` 반환

## 8. Database 최적화

초기 PostgreSQL Index 후보:

```text
responses(project_id, created_at)
verifications(project_id, created_at)
claims(verification_id)
evidence(provider, external_id, revision)
source_snapshots(content_hash)
findings(verification_id, severity)
```

대형 원문은 PostgreSQL에 직접 저장하지 않고 Object Storage에 저장합니다.

## 9. API 최적화

- `Idempotency-Key` 지원
- 대형 문서는 Background Response
- 진행 상황은 SSE
- 완료 알림은 서명된 Webhook
- Response 본문에는 Summary를 반환하고 대형 Trace는 별도 Resource로 분리
- Pagination 없는 무제한 Finding 배열 금지

## 10. Observability

다음 단계별 비용과 시간을 측정합니다.

```text
ingestion
normalization
claim_extraction
entity_resolution
source_retrieval
calculation
entailment
policy_evaluation
```

필수 Metric:

- p50/p95/p99 Latency
- Claim당 처리 비용
- Provider별 오류율
- Cache Hit Rate
- LLM Token Cost
- `inconclusive` 비율
- False Critical Rate
