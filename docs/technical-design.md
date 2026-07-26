# 기술 설계

## 제품 경계

Lafinvest Verify는 금융 AI 결과를 검증합니다. 투자 추천이나 주문 실행을 담당하지 않습니다.

```text
Response = 실행과 전달
Verification = 감사·재검증·보존·평가
Evidence Provider = 공식 원천 Metadata·원문 획득
```

## 현재 Architecture

```text
POST /v1/responses
        │
        ▼
ResponseService
        │
        ├── EvidenceResolver
        │      └── SEC EDGAR Provider
        │
        ├── VerificationEngine
        │      └── Point-in-time Check
        │
        └── Repository Port
```

## Evidence Resolution

`EvidenceResolver`는 Provider별 구현을 Registry로 관리합니다. Client가 이미 신뢰 가능한 `published_at`을 전달한 Source는 그대로 사용하고, Managed Provider Source에서 시점 Metadata가 비어 있으면 Adapter가 보강합니다.

Provider 오류는 전체 API를 500으로 실패시키지 않습니다.

```text
Provider 성공  → resolved
Provider 미설정 → unavailable / provider_not_configured
Provider 404    → unavailable / evidence_not_found
Provider 장애   → unavailable / evidence_provider_unavailable
```

검증 엔진은 `unavailable` Source를 근거 부족으로 처리하여 `inconclusive`를 반환합니다.

## SEC Client

- `data.sec.gov/submissions/CIK##########.json`
- `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`
- 조직과 연락 이메일을 포함한 `User-Agent`
- 기본 8 req/s Rate Limit
- Path 단위 Lock으로 Cache Stampede 방지
- 기본 60초 In-memory Cache
- Timeout과 HTTP 오류를 Domain Error로 변환

## Hash 의미

- `metadata_hash`: Provider Metadata Snapshot의 Hash
- `content_hash`: 실제 원문 Byte의 Hash

`source_snapshot`은 `content_hash`가 존재할 때만 인정합니다. Metadata만 조회한 SEC Filing은 `source_referenced`입니다.

## 시간 정합성

SEC Acceptance Time은 정확한 웹 공개 시각이 아닙니다. 현재는 미국 동부 시간으로 해석하고 3분의 안전 여유를 더합니다.

```text
acceptanceDateTime
+ 3분 safety lag
= published_at estimate
```

추정 근거는 `timestamp_basis=sec_acceptance_estimate`로 응답에 포함합니다.

## 보안 기준

- User-Agent 연락처는 환경변수로만 설정
- 외부 Provider URL은 코드에 고정된 Base URL만 사용
- 사용자 입력 URI는 Provider별 Parser로 검증
- 임의 HTTP URL Fetch는 허용하지 않음
- Provider 오류 세부 내용은 내부 로그와 안정된 Error Code로 분리
- 향후 원문 다운로드는 Private Network 차단과 크기 제한을 적용

## 다음 Architecture 확장

```text
SEC Metadata Provider
        ↓
Filing Document Snapshot
        ↓
XBRL Fact Mapper
        ↓
Fiscal Period Resolver
        ↓
Versioned Formula Engine
        ↓
Numeric Verification
```
