# ADR-0003: SEC Filing Content-addressed Snapshot

- 상태: 승인
- 날짜: 2026-07-26

## 배경

SEC Filing Metadata만 저장하면 당시 사용한 원문 Byte를 재현할 수 없습니다. 동일 URI의 문서가 외부에서 변경되거나 Retrieval 결과가 달라지는 상황을 막으려면 검증에 사용한 원문을 Hash 기반으로 고정해야 합니다.

## 결정

SEC Filing Source는 Metadata 확인 후 Complete Submission Text를 다운로드하고, SHA-256 Content Hash를 Key로 Snapshot Store에 저장합니다.

```text
SEC Submissions Metadata
          ↓
Complete Submission Text
          ↓
      SHA-256
          ↓
Content-addressed Snapshot Store
          ↓
EvidenceSource.content_hash
EvidenceSource.snapshot_uri
```

Snapshot URI는 실제 filesystem 경로를 외부에 노출하지 않고 다음 내부 형식을 사용합니다.

```text
snapshot://sha256/{digest}
```

## 저장 대상

초기에는 Primary Document 하나가 아니라 Filing 전체를 포함하는 Complete Submission Text를 저장합니다.

이유:

- Filing Header와 제출 문서 전체를 한 Snapshot으로 고정할 수 있음
- Exhibit와 Inline XBRL 참조의 출발점을 보존할 수 있음
- Accession Number와 직접 대응하는 공식 원문 단위임
- 향후 Primary Document와 Exhibit 분리는 이 Snapshot에서 파생 가능함

## 보안과 운영 제약

- Snapshot 크기는 기본 100 MiB로 제한한다.
- SEC 전체 요청량은 Metadata와 원문 다운로드를 합쳐 10 req/s 아래로 유지한다.
- 파일명이나 외부 경로를 Storage Path로 직접 사용하지 않는다.
- Local filesystem Store는 개발 전용이다.
- Production에서는 S3-compatible Object Storage와 별도 Metadata Database를 사용한다.
- API에는 실제 Local 경로가 아닌 Content-addressed URI만 반환한다.

## 결과

장점:

- 같은 검증을 동일 원문으로 재현할 수 있음
- `source_snapshot` 근거 수준을 실제 저장된 Byte에 연결할 수 있음
- 중복 원문은 Hash 기반으로 한 번만 저장함
- 향후 Citation Locator와 XBRL Parser가 안정적인 입력을 사용함

한계:

- Local Store는 단일 Instance에서만 유효함
- Snapshot Lifecycle, Retention과 Tenant Encryption은 아직 없음
- SEC 과거 Submission 보조 파일 검색은 별도 단계로 남음
