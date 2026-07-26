# 검증 데이터 설계

## 1. 기본 원칙

Lafinvest Verify의 결과는 LLM의 기억이나 일반 Web Search 결과를 사실의 최종 근거로 사용하지 않습니다.

검증은 가능한 한 다음 구조를 따릅니다.

```text
AI가 생성한 Claim
→ Entity·기간·Metric 정규화
→ 공식 원천 데이터 조회
→ 원문 Snapshot 고정
→ 결정론적 계산
→ Claim과 결과 비교
→ Evidence가 연결된 Finding 생성
```

모든 Source에는 최소한 다음 Metadata를 저장합니다.

- `provider`
- `source_type`
- `authority`
- `uri`
- `published_at`
- `retrieved_at`
- `content_hash`
- `revision`

## 2. Source 우선순위

### Tier 1 — 규제기관 원문

#### SEC EDGAR

용도:

- 미국 기업 제출 이력과 Filing Metadata
- 10-K, 10-Q, 8-K, 20-F 등의 원문
- XBRL `companyfacts`, `companyconcept`, `frames`
- CIK, Ticker와 기업명 매핑

공식 문서:

- https://www.sec.gov/search-filings/edgar-application-programming-interfaces
- https://www.sec.gov/data-research/structured-data/inline-xbrl

운영 전략:

- 신규 Filing은 `submissions`와 `companyfacts` API로 증분 수집
- 대규모 초기 적재는 SEC Bulk ZIP 사용
- 숫자 Claim은 XBRL Fact를 우선 사용하되 Filing 원문의 Context와 Footnote를 함께 보존
- 기업 확장 Taxonomy는 표준 Taxonomy와 별도로 Mapping

#### Open DART

용도:

- 한국 기업 공시 목록과 접수번호
- 사업·반기·분기보고서 원문 XML
- 주요 재무계정과 전체 재무제표
- 주요사항보고서 및 정정 공시
- DART `corp_code` 기반 기업 식별

공식 문서:

- https://opendart.fss.or.kr/intro/main.do
- https://opendart.fss.or.kr/guide/main.do

운영 전략:

- 공시 목록 API로 증분 수집
- 원문 XML은 Object Storage에 Content-addressed 방식으로 저장
- 연결·별도, 보고서 코드, 사업연도, 재무제표 구분을 복합 Key로 사용
- 정정 공시는 이전 Revision을 덮어쓰지 않고 별도 Version으로 보존

### Tier 2 — 기업 공식 자료

대상:

- Investor Relations 페이지
- Earnings Release
- Presentation
- 공식 Transcript
- 기업 보도자료

규제기관 공시보다 먼저 공개되거나 공시에 없는 Guidance를 포함할 수 있습니다. 단, 기업이 직접 작성한 자료이므로 주장 검증 시 `issuer_disclosure`로 분리합니다.

### Tier 3 — 공식 거시경제 데이터

#### FRED / ALFRED

용도:

- 금리, 물가, 고용, GDP 등 거시경제 시계열
- 발표 당시 이용 가능했던 Vintage 데이터
- 경제 데이터 Revision 검증

공식 문서:

- https://fred.stlouisfed.org/docs/api/fred/overview.html

과거 시점 검증에는 최신 수정값인 FRED만 사용하지 않고, 당시 공개값을 확인할 수 있는 ALFRED Real-time Period를 사용해야 합니다.

### Tier 4 — 고객 제공 자료

대상:

- 내부 리서치 보고서
- 자체 Consensus
- 계약된 시장 데이터
- 사내 Data Warehouse

고객 제공 자료는 `customer` Authority로 구분합니다. Lafinvest는 자료의 출처를 보증하지 않으며, 고객 자료와 공식 공시가 충돌하면 이를 Finding으로 반환해야 합니다.

### Tier 5 — 제3자 데이터

대상:

- 뉴스
- Analyst Consensus
- 시장 가격
- Alternative Data

원칙:

- 단독으로 회계 수치의 최종 근거가 될 수 없음
- 라이선스 범위와 지연 여부를 기록
- 공식 Source와 충돌하면 공식 Source를 우선
- 실시간 가격은 Provider의 Timestamp와 Market Session을 반드시 보존

## 3. Source 선택 규칙

```text
규제기관 원문
> 기업 공식 자료
> 공식 거시경제 데이터
> 고객 제공 자료
> 신뢰 가능한 제3자 자료
> 일반 Web 문서
```

이 우선순위는 무조건적인 진실 순위가 아니라 **검증 가능한 원문과 책임 주체가 명확한 정도**를 의미합니다.

## 4. Point-in-time 데이터

금융 검증에서는 같은 값이라도 다음 시점이 다릅니다.

- `effective_at`: 값이 적용되는 회계·경제 기간
- `published_at`: 외부에 최초 공개된 시점
- `received_at`: 규제기관이 접수한 시점
- `revised_at`: 정정 또는 수정된 시점
- `retrieved_at`: Lafinvest가 수집한 시점

과거 분석을 재현할 때는 `published_at <= as_of`인 자료만 사용할 수 있습니다. 최신 Revision을 과거 분석에 소급 적용하면 Look-ahead Bias가 발생합니다.

## 5. 현재 구현과 예정 구현

현재 코드에서 실제로 사용하는 데이터는 Client가 전달한 Source Metadata뿐입니다.

```text
현재 구현:
as_of ↔ published_at 비교
```

아직 구현되지 않은 항목:

- SEC API 호출
- Open DART API 호출
- 원문 Snapshot 다운로드
- XBRL / DART Fact 정규화
- Formula Library
- Citation Entailment
- Claim Extraction

따라서 위 기능이 필요한 요청은 `passed`가 아니라 `inconclusive`로 반환합니다.
