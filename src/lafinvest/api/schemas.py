from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from lafinvest.domain.models import (
    CheckType,
    Severity,
    SourceAuthority,
    SourceResolutionStatus,
    SourceTimestampBasis,
    SourceType,
    VerificationBasis,
    VerificationStatus,
)


class SourceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    provider: str = Field(min_length=1, max_length=50)
    source_type: SourceType
    authority: SourceAuthority
    uri: str = Field(min_length=1, max_length=2_048)
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    content_hash: str | None = Field(default=None, max_length=128)
    metadata_hash: str | None = Field(default=None, max_length=128)
    revision: str | None = Field(default=None, max_length=100)
    snapshot_uri: str | None = Field(default=None, max_length=2_048)
    snapshot_type: str | None = Field(default=None, max_length=100)
    content_type: str | None = Field(default=None, max_length=255)
    content_size_bytes: int | None = Field(default=None, ge=0)

    @field_validator("published_at", "retrieved_at")
    @classmethod
    def require_timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("datetime must include a timezone")
        return value


class TaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["financial_verification"] = "financial_verification"
    checks: list[CheckType] = Field(default_factory=lambda: list(CheckType))
    policy: Literal["standard", "strict"] = "standard"
    as_of: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("as_of")
    @classmethod
    def require_as_of_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("as_of must include a timezone")
        return value


class ResponseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = "lafinvest-verify-1"
    input: str = Field(min_length=1, max_length=100_000)
    task: TaskRequest = Field(default_factory=TaskRequest)
    sources: list[SourceRequest] = Field(default_factory=list, max_length=100)
    metadata: dict[str, str] = Field(default_factory=dict)


class EvidenceSourceSchema(BaseModel):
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
    resolution_status: SourceResolutionStatus
    resolution_error: str | None = None
    timestamp_basis: SourceTimestampBasis


class FindingSchema(BaseModel):
    id: str
    type: Literal["finding"] = "finding"
    category: str
    severity: Severity
    explanation: str
    check: CheckType
    claim_text: str | None = None
    expected: Any | None = None
    actual: Any | None = None
    deterministic: bool
    evidence_source_ids: list[str]


class VerificationSummarySchema(BaseModel):
    total_claims: int
    verified: int
    unsupported: int
    contradicted: int
    numeric_errors: int


class VerificationResultSchema(BaseModel):
    id: str
    type: Literal["verification_result"] = "verification_result"
    verification_id: str
    status: VerificationStatus
    score: float | None
    basis: VerificationBasis
    resolved_checks: list[CheckType]
    unresolved_checks: list[CheckType]
    limitations: list[str]
    summary: VerificationSummarySchema


class MessageSchema(BaseModel):
    id: str
    type: Literal["message"] = "message"
    role: Literal["assistant"] = "assistant"
    content: list[dict[str, str]]


class ResponseSchema(BaseModel):
    id: str
    object: Literal["response"] = "response"
    created_at: datetime
    completed_at: datetime
    status: Literal["completed"] = "completed"
    model: str
    output: list[VerificationResultSchema | FindingSchema | MessageSchema]
    metadata: dict[str, str]


class VerificationSchema(BaseModel):
    id: str
    object: Literal["verification"] = "verification"
    status: VerificationStatus
    score: float | None
    basis: VerificationBasis
    policy: str
    checks: list[CheckType]
    resolved_checks: list[CheckType]
    unresolved_checks: list[CheckType]
    summary: VerificationSummarySchema
    findings: list[FindingSchema]
    sources: list[EvidenceSourceSchema]
    limitations: list[str]
    as_of: datetime
    created_at: datetime
    engine: dict[str, str]


class ModelSchema(BaseModel):
    id: str
    object: Literal["model"] = "model"
    owned_by: str = "laflabs"
