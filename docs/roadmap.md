# 개발 로드맵

## 현재 판단

기초 API와 검증 판정 정책은 안정화됐으며, 공식 데이터 Adapter를 추가할 수 있는 단계입니다. 다만 수치 검증은 Source Metadata만으로 수행할 수 없으므로 **원문 Snapshot·Fact 정규화·기간 해석**이 선행돼야 합니다.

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
- [ ] SEC Filing 원문 다운로드와 Content-addressed Snapshot
- [ ] SEC Company Facts 정규화
- [ ] Open DART 공시 Metadata Adapter
- [ ] Open DART 원문 XML Snapshot

## Milestone 2 — Numeric Verification MVP

- [ ] PostgreSQL와 Migration
- [ ] Object Storage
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

1. SEC Filing 원문 Snapshot 저장
2. Company Facts의 최소 Fact Schema 정의
3. `Revenue`, `OperatingIncome`, `NetIncome` 세 Metric부터 정규화
4. Fiscal Period Resolver 연결
5. 첫 번째 결정론적 수치 검증 구현

PostgreSQL은 Source와 Verification 이력을 영속화하기 직전에 도입하고, 현재 단계에서는 Domain Contract와 Adapter 정확성을 먼저 검증합니다.
