# 검증 판정 정책

## 1. 상태 정의

### `passed`

요청된 모든 Check가 실제로 실행됐고 오류가 발견되지 않은 경우에만 반환합니다.

### `warning`

요청된 모든 Check는 실행됐지만 낮거나 중간 수준의 Finding이 존재합니다.

### `failed`

`high` 또는 `critical` Finding이 확인됐습니다.

### `inconclusive`

Source, Metadata 또는 검증 Engine이 부족해 요청된 Check 중 하나 이상을 완료하지 못했습니다.

`inconclusive`는 `passed`로 처리하면 안 됩니다.

## 2. Score 정책

- `passed`: 기본 `1.0`
- `warning`: 확인된 경고에 따라 감점
- `failed`: 현재 기초 구현에서는 `0.0`
- `inconclusive`: `null`

근거가 부족한 결과에 임의의 점수를 부여하면 신뢰도가 있는 것처럼 오해될 수 있으므로 `null`을 사용합니다.

## 3. 완료 검사와 미완료 검사

모든 Verification은 다음 필드를 반환합니다.

```json
{
  "resolved_checks": ["point_in_time"],
  "unresolved_checks": ["numeric_accuracy"],
  "limitations": [
    "SEC/DART Fact와 Formula Engine이 아직 연결되지 않아 수치 정확도를 판정하지 않습니다."
  ]
}
```

Client는 최종 `status`만 확인하지 말고 필요한 Check가 `resolved_checks`에 포함됐는지 확인해야 합니다.

## 4. 검증 근거 수준

### `input_only`

텍스트만 입력된 상태입니다. 원문 대조가 필요한 검사는 완료할 수 없습니다.

### `source_referenced`

Source URI와 Metadata가 제공됐지만 원문 Hash가 없습니다. 이후 Source가 변경될 수 있으므로 완전한 재현은 보장하지 않습니다.

### `source_snapshot`

모든 Source가 Content Hash를 포함합니다. 장기적으로는 Object Storage의 불변 Snapshot과 연결합니다.

## 5. 백분율 판정 금지 원칙

다음 규칙은 사용하지 않습니다.

```text
백분율이 100%를 넘으면 오류
백분율이 -100%보다 작으면 오류
```

이유:

- 매출과 이익 성장률은 100%를 넘을 수 있음
- 전년도 값이 작거나 음수이면 변화율 해석이 복잡함
- 영업손실이 매출보다 커 Margin이 -100% 아래로 내려갈 수 있음
- Leveraged 상품이나 파생상품의 수익률 범위가 다름
- Percentage Point와 Percent Change가 서로 다름

숫자 검증은 Metric Definition, 기간, 단위, 회계 기준과 원본 Fact가 모두 확인된 뒤 수행해야 합니다.

## 6. 현재 Capability Matrix

| Check | 지원 여부 | 비고 |
|---|---|---|
| `point_in_time` | 부분 지원 | Source Metadata 기반 |
| `numeric_accuracy` | 미지원 | Formula Engine 필요 |
| `period_consistency` | 미지원 | Period Resolver 필요 |
| `citation_entailment` | 미지원 | 원문 및 Semantic Engine 필요 |
| `claims` | 미지원 | Claim Extraction 필요 |
| `internal_consistency` | 미지원 | Claim Graph 필요 |
