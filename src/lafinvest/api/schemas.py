from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from lafinvest.domain.models import CheckType, Severity, VerificationStatus


class TaskRequest(BaseModel):
    type: Literal["financial_verification"] = "financial_verification"
    checks: list[CheckType] = Field(default_factory=lambda: list(CheckType))
    policy: Literal["standard", "strict"] = "standard"


class ResponseCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model: str = "lafinvest-verify-1"
    input: str = Field(min_length=1, max_length=100_000)
    task: TaskRequest = Field(default_factory=TaskRequest)
    sources: list[str] = Field(default_factory=list)
    metadata: dict[str, str] = Field(default_factory=dict)


class FindingSchema(BaseModel):
    id: str
    type: Literal["finding"] = "finding"
    category: str
    severity: Severity
    explanation: str
    claim_text: str | None = None
    expected: Any | None = None
    actual: Any | None = None
    deterministic: bool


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
    score: float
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
    score: float
    policy: str
    checks: list[CheckType]
    summary: VerificationSummarySchema
    findings: list[FindingSchema]
    as_of: datetime
    created_at: datetime
    engine: dict[str, str]


class ModelSchema(BaseModel):
    id: str
    object: Literal["model"] = "model"
    owned_by: str = "laflabs"
