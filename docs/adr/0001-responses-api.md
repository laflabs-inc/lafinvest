# ADR-0001: Responses 스타일의 Canonical Execution API

- 상태: 승인
- 날짜: 2026-07-26

## 배경

금융 검증에는 Text, File, Source Retrieval, 결정론적 계산, Model 호출, Streaming과 Background Processing이 포함될 수 있습니다. 기능마다 별도 Endpoint를 만들면 개발 경험과 실행 이력이 분산됩니다.

## 결정

공개 실행 Interface는 `POST /v1/responses`로 통일하고, 검증 결과는 별도의 `Verification` Domain Resource로 보존합니다.

```text
Response
├── 실행 상태
├── Output Item
├── Usage
└── Verification Reference

Verification
├── 요청된 Check
├── 완료·미완료 Check
├── Finding
├── Evidence Source
├── Engine Version
├── Limitation
└── 감사 이력
```

API 사용 경험은 현대적인 Responses API를 참고하지만 OpenAI Wire Compatibility를 약속하지 않습니다.

## 이유

- 개발자는 하나의 실행 Endpoint만 학습하면 됨
- Text, File, Tool과 Streaming을 같은 구조로 확장 가능
- Verification은 재검증, Batch, Eval과 Audit에 독립적으로 사용 가능
- 특정 Model Provider나 MCP에 Domain Core가 종속되지 않음

## 제약

- Lafinvest 사용 사례가 없는 Parameter를 복제하지 않음
- Domain Model은 외부 Model Provider Schema와 분리
- MCP는 같은 Application Service를 사용하는 Adapter로 구현
- `passed`는 모든 요청 Check가 실제로 해결된 경우에만 허용
