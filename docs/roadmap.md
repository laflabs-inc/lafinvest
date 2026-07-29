# 개발 로드맵

## 현재 판단

기초 API, 검증 판정 정책, SEC Metadata Adapter와 원문 Snapshot 기반이 안정화됐습니다. 이제 원문 재현성이 확보됐으므로 **Company Facts 정규화와 Fiscal Period 해석**으로 진행할 수 있습니다.

## Milestone 0 — 기초 구조

- [x] Responses 스타일 REST Contract
- [x] Verification Domain Aggregate
- [x] Repository Port와 In-memory Adapter
- [x] Source Metadata Domain
- [x] Point-in-time 검사
- [x] 근거 부족 시 `inconclusive` 정책
- [x] 테스트와 CI
- [x] 한글 기술 문서

## Milestone 1 — Evidence Foundation

- [x] Evidence Provider Protocol과 Registry
- [x] SEC Submissions Metadata Adapter
- [x] SEC CIK·Accession URI 정규화
- [x] SEC `User-Agent` 정책과 8 req/s Rate Limit
- [x] 요청 병합 Lock과 Short TTL Cache
- [x] Provider 실패를 명시하는 Source Resolution 상태
- [x] SEC Acceptance Time 기반 보수적 공개 시점 추정
- [ ] SEC 과거 Submission 보조 파일 조회
- [x] SEC Complete Submission 원문 다운로드
- [x] Content-addressed Snapshot과 `content_hash`
- [ ] SEC Company Facts 정규화
- [ ] Open DART 공시 Metadata Adapter
- [ ] Open DART 원문 XML Snapshot

## Milestone 2 — Numeric Verification MVP

- [ ] PostgreSQL와 Migration
- [ ] Production Object Storage Adapter
- [ ] 미국·한국 Entity Resolver
- [ ] Fiscal Period Resolver
- [ ] XBRL / DART Fact Mapper
- [ ] Versioned Formula Library
- [ ] 연결·별도 및 GAAP·Non-GAAP 구분
- [ ] API Key와 Project Scope

## Milestone 3 — Citation Verification

- [ ] Claim Extraction
- [ ] Citation Presence와 Coverage
- [ ] Entity·Metric·기간·단위·통화 검사
- [ ] Semantic Entailment
- [ ] Internal Consistency Graph
- [ ] Streaming Event

## Milestone 4 — Production Delivery

- [ ] Background Response
- [ ] 서명된 Webhook과 Replay
- [ ] Idempotency
- [ ] Batch Verification
- [ ] Usage와 Billing
- [ ] Python / TypeScript SDK
- [ ] MCP Adapter

## Milestone 5 — Evals

- [ ] SEC / DART Benchmark Dataset
- [ ] Numeric Error Precision / Recall
- [ ] Temporal Leakage Benchmark
- [ ] Model·Prompt Regression Gate
- [ ] Production Drift Report

## 다음 권장 Step

1. Company Facts의 최소 Fact Schema 정의
2. `Revenue`, `OperatingIncome`, `NetIncome` 세 Metric 정규화
3. Fiscal Period Resolver 연결
4. 첫 번째 결정론적 수치 검증 구현
5. SEC 과거 Submission 보조 파일 조회

Local filesystem Snapshot Store는 개발 단계의 Adapter입니다. 운영 배포 전에는 S3-compatible Object Storage Adapter와 PostgreSQL Metadata 영속화를 추가해야 합니다.
