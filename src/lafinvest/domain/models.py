from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class VerificationStatus(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CheckType(StrEnum):
    CLAIMS = "claims"
    NUMERIC_ACCURACY = "numeric_accuracy"
    PERIOD_CONSISTENCY = "period_consistency"
    CITATION_ENTAILMENT = "citation_entailment"
    POINT_IN_TIME = "point_in_time"
    INTERNAL_CONSISTENCY = "internal_consistency"


@dataclass(frozen=True, slots=True)
class Finding:
    id: str
    category: str
    severity: Severity
    explanation: str
    claim_text: str | None = None
    expected: Any | None = None
    actual: Any | None = None
    deterministic: bool = False


@dataclass(frozen=True, slots=True)
class VerificationSummary:
    total_claims: int
    verified: int
    unsupported: int
    contradicted: int
    numeric_errors: int


@dataclass(frozen=True, slots=True)
class Verification:
    id: str
    status: VerificationStatus
    score: float
    policy: str
    checks: tuple[CheckType, ...]
    summary: VerificationSummary
    findings: tuple[Finding, ...]
    as_of: datetime
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    engine_version: str = "baseline-0.1.0"


@dataclass(frozen=True, slots=True)
class Response:
    id: str
    model: str
    input_text: str
    verification_id: str
    output_text: str
    metadata: dict[str, str]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime = field(default_factory=lambda: datetime.now(UTC))
