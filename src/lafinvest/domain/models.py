from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class VerificationStatus(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"
    INCONCLUSIVE = "inconclusive"


class VerificationBasis(StrEnum):
    INPUT_ONLY = "input_only"
    SOURCE_REFERENCED = "source_referenced"
    SOURCE_SNAPSHOT = "source_snapshot"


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


class SourceType(StrEnum):
    REGULATORY_FILING = "regulatory_filing"
    ISSUER_DISCLOSURE = "issuer_disclosure"
    MACRO_DATA = "macro_data"
    CUSTOMER_DOCUMENT = "customer_document"
    THIRD_PARTY = "third_party"


class SourceAuthority(StrEnum):
    PRIMARY = "primary"
    CUSTOMER = "customer"
    SECONDARY = "secondary"


class SourceResolutionStatus(StrEnum):
    PROVIDED = "provided"
    RESOLVED = "resolved"
    UNAVAILABLE = "unavailable"


class SourceTimestampBasis(StrEnum):
    PROVIDED = "provided"
    SEC_ACCEPTANCE_ESTIMATE = "sec_acceptance_estimate"


@dataclass(frozen=True, slots=True)
class EvidenceSource:
    id: str
    provider: str
    source_type: SourceType
    authority: SourceAuthority
    uri: str
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    content_hash: str | None = None
    metadata_hash: str | None = None
    revision: str | None = None
    snapshot_uri: str | None = None
    snapshot_type: str | None = None
    content_type: str | None = None
    content_size_bytes: int | None = None
    resolution_status: SourceResolutionStatus = SourceResolutionStatus.PROVIDED
    resolution_error: str | None = None
    timestamp_basis: SourceTimestampBasis = SourceTimestampBasis.PROVIDED


@dataclass(frozen=True, slots=True)
class Finding:
    id: str
    category: str
    severity: Severity
    explanation: str
    check: CheckType
    claim_text: str | None = None
    expected: Any | None = None
    actual: Any | None = None
    deterministic: bool = False
    evidence_source_ids: tuple[str, ...] = ()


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
    score: float | None
    basis: VerificationBasis
    policy: str
    checks: tuple[CheckType, ...]
    resolved_checks: tuple[CheckType, ...]
    unresolved_checks: tuple[CheckType, ...]
    summary: VerificationSummary
    findings: tuple[Finding, ...]
    sources: tuple[EvidenceSource, ...]
    limitations: tuple[str, ...]
    as_of: datetime
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    engine_version: str = "baseline-0.4.0"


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
