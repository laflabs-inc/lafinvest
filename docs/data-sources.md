# 검증 데이터 설계

## 기본 원칙

Lafinvest Verify는 LLM의 기억이나 일반 Web Search 결과를 금융 사실의 최종 근거로 사용하지 않습니다.

```text
AI Claim
→ Entity·기간·Metric 정규화
→ 공식 원천 조회
→ Metadata와 원문 Snapshot 보존
→ 결정론적 계산
→ Claim 비교
→ Evidence가 연결된 Finding
```

모든 Source는 가능한 범위에서 다음 정보를 보존합니다.

- `provider`
- `source_type`
- `authority`
- `uri`
- `published_at`
- `retrieved_at`
- `metadata_hash`
- `content_hash`
- `revision`
- `resolution_status`
- `timestamp_basis`

## Source 우선순위

1. **규제기관 원문** — SEC EDGAR, Open DART
2. **기업 공식 원문** — IR 공시, 실적 발표 자료
3. **공식 거시경제 데이터** — FRED, ALFRED
4. **고객 제공 자료** — 내부 보고서, 자체 데이터베이스
5. **제3자 자료** — 뉴스, Consensus, 시장 데이터

이는 절대적인 진실 순위가 아니라 책임 주체와 재현 가능성이 명확한 순서입니다.

## SEC EDGAR

### 공식 API

- Submissions: `https://data.sec.gov/submissions/CIK##########.json`
- Company Facts: `https://data.sec.gov/api/xbrl/companyfacts/CIK##########.json`
- Company Concept와 Frames는 후속 단계에서 추가

공개 데이터 API에는 API Key가 필요하지 않지만 자동화 요청은 SEC Fair Access 정책을 따라야 합니다.

### 현재 구현

`sec://filing/{cik}/{accession_number}` URI를 받아 다음 과정을 수행합니다.

1. CIK를 10자리로 정규화
2. Accession Number 형식 검증
3. Submissions API 조회
4. Recent Filing에서 Accession 일치 확인
5. Form·Report Date·Acceptance Time·Primary Document 추출
6. Metadata Canonical JSON의 `metadata_hash` 생성
7. Source Resolution 상태를 `resolved`로 변경

현재는 실제 Filing HTML·XBRL Byte를 내려받지 않으므로 `content_hash`를 생성하지 않습니다.

### 공개 시점

SEC 안내에 따르면 Acceptance Time과 실제 웹 공개 시점 사이에는 지연이 있을 수 있고, 정확한 최초 공개 Timestamp는 제공되지 않습니다.

현재 정책:

```text
acceptanceDateTime (America/New_York)
+ 3분 Safety Lag
= published_at 추정값
```

- `timestamp_basis=sec_acceptance_estimate`
- Acceptance Time이 없으면 Filing Date로 임의 대체하지 않음
- 정확한 시각이 없으면 `inconclusive`

### 요청 최적화

- SEC 공개 상한 10 req/s보다 낮은 기본 8 req/s
- 동일 Path 요청을 Lock으로 병합
- 기본 60초 In-memory TTL Cache
- 404와 Provider 장애를 안정된 Domain Error Code로 변환
- 대규모 Backfill은 향후 Bulk ZIP 사용

### 현재 한계

- Submissions의 `recent` 배열만 검색
- 오래된 Filing 보조 JSON 미조회
- Filing 원문 Snapshot 미지원
- Company Facts는 HTTP Client만 있으며 Fact Mapping 미지원

## Open DART

예정 범위:

- 공시 목록과 접수번호
- 사업·반기·분기보고서 원문 XML
- 주요 재무계정 및 전체 재무제표
- 정정공시 Revision
- `corp_code` 기반 Entity Mapping

DART Adapter는 SEC와 같은 `EvidenceProvider` Protocol을 사용하되 API Key, 한국 표준시와 정정공시 계보를 별도로 처리합니다.

## Hash 구분

| 필드 | 의미 |
|---|---|
| `metadata_hash` | Provider 응답에서 추출한 Metadata Snapshot Hash |
| `content_hash` | 실제 원문 Byte Hash |

`source_snapshot`은 `content_hash`가 있을 때만 인정합니다. Metadata만 고정한 Source는 `source_referenced`입니다.

## Point-in-time 원칙

금융 Source에는 서로 다른 시간이 존재합니다.

- `effective_at`: 값이 적용되는 기간
- `received_at`: 규제기관 접수 시점
- `published_at`: 외부 이용 가능 시점 또는 보수적 추정값
- `revised_at`: 정정 시점
- `retrieved_at`: Lafinvest 수집 시점

과거 분석에서는 `published_at <= as_of`를 만족하는 Revision만 사용할 수 있습니다. 최신 수정값을 과거 분석에 적용하면 Look-ahead Bias가 발생합니다.
