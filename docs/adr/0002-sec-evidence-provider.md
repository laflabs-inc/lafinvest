# ADR-0002: SEC EDGAR Evidence Provider

- 상태: 승인
- 날짜: 2026-07-26

## 배경

`point_in_time` 검증을 Client가 직접 입력한 `published_at`에만 의존하면 값의 신뢰성을 확인할 수 없습니다. 공식 규제기관 Metadata를 자동 조회하고, Provider 실패와 미설정을 결과에 명시해야 합니다.

## 결정

SEC EDGAR를 첫 번째 Managed Evidence Provider로 구현합니다.

```text
sec://filing/{cik}/{accession_number}
        ↓
SEC Submissions API
        ↓
CIK·Accession 일치 확인
        ↓
Acceptance Time·Form·Report Date Snapshot
        ↓
EvidenceSource Metadata 보강
        ↓
Point-in-time Verification
```

## 운영 정책

- SEC 요청에는 조직명과 연락 이메일을 포함한 `User-Agent`를 사용한다.
- SEC의 공개 Fair Access 상한 10 req/s보다 낮은 8 req/s를 기본값으로 사용한다.
- 동일 Path는 요청 Lock으로 병합하고 60초 TTL Cache를 사용한다.
- Provider 미설정·404·통신 장애는 검증 실패가 아니라 `unavailable` Source로 기록한다.
- `metadata_hash`는 SEC 응답에서 추출한 Filing Metadata Snapshot의 Hash다.
- 원문을 내려받지 않았으므로 `content_hash`를 생성하지 않는다.

## 공개 시점 해석

SEC는 정확한 웹 공개 시각을 제공하지 않고, Acceptance Time 이후 보통 1~3분 내 Filing이 노출될 수 있다고 안내합니다. 이에 따라 Acceptance Time에 3분을 더한 보수적 추정값을 사용합니다.

- Timestamp Basis: `sec_acceptance_estimate`
- `strict` 정책에서는 추정 시점을 사용했다는 Warning을 남긴다.
- Acceptance Time이 없으면 Filing Date로 임의 대체하지 않고 `inconclusive`로 처리한다.

## 결과

장점:

- Client가 공개 시각을 직접 신뢰 입력할 필요가 줄어든다.
- SEC 정책 준수와 요청 최적화가 Provider 내부에 집중된다.
- 향후 Open DART·FRED Provider가 동일한 Registry를 사용할 수 있다.

한계:

- 현재는 Submissions Payload의 Recent Filing만 검색한다.
- Filing 원문과 XBRL Fact는 아직 Snapshot하지 않는다.
- 정확한 최초 웹 공개 시각이 아니므로 엄격한 초단위 검증에는 사용할 수 없다.
