import re
from datetime import UTC, datetime
from typing import Protocol
from uuid import uuid4

from lafinvest.domain.models import (
    CheckType,
    Finding,
    Response,
    Severity,
    Verification,
    VerificationStatus,
    VerificationSummary,
)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex}"


class ResponseRepository(Protocol):
    async def add(self, response: Response) -> None: ...
    async def get(self, response_id: str) -> Response | None: ...


class VerificationRepository(Protocol):
    async def add(self, verification: Verification) -> None: ...
    async def get(self, verification_id: str) -> Verification | None: ...


class ResponseService:
    def __init__(
        self,
        responses: ResponseRepository,
        verifications: VerificationRepository,
    ) -> None:
        self.responses = responses
        self.verifications = verifications

    async def create(
        self,
        *,
        model: str,
        input_text: str,
        checks: tuple[CheckType, ...],
        policy: str,
        sources: tuple[str, ...],
        metadata: dict[str, str],
    ) -> tuple[Response, Verification]:
        findings: list[Finding] = []
        for match in re.finditer(r"(-?\d+(?:\.\d+)?)\s*%", input_text):
            value = float(match.group(1))
            if value < -100 or value > 100:
                findings.append(
                    Finding(
                        id=new_id("find"),
                        category="numeric_range_error",
                        severity=Severity.CRITICAL,
                        explanation="Percentage is outside the baseline valid range.",
                        claim_text=match.group(0),
                        expected="-100% to 100%",
                        actual=value,
                        deterministic=True,
                    )
                )

        unsupported = 0
        if CheckType.CITATION_ENTAILMENT in checks and not sources:
            unsupported = 1
            findings.append(
                Finding(
                    id=new_id("find"),
                    category="insufficient_evidence",
                    severity=Severity.MEDIUM,
                    explanation="Citation verification requires at least one source.",
                )
            )

        if any(f.severity in {Severity.CRITICAL, Severity.HIGH} for f in findings):
            status = VerificationStatus.FAILED
        elif unsupported:
            status = VerificationStatus.INCONCLUSIVE
        elif findings:
            status = VerificationStatus.WARNING
        else:
            status = VerificationStatus.PASSED

        score = max(0.0, 1.0 - len(findings) * 0.25)
        verification = Verification(
            id=new_id("ver"),
            status=status,
            score=score,
            policy=policy,
            checks=checks,
            summary=VerificationSummary(
                total_claims=max(1, len(re.findall(r"\d", input_text))),
                verified=0 if findings else 1,
                unsupported=unsupported,
                contradicted=0,
                numeric_errors=sum(f.category == "numeric_range_error" for f in findings),
            ),
            findings=tuple(findings),
            as_of=datetime.now(UTC),
        )
        response = Response(
            id=new_id("resp"),
            model=model,
            input_text=input_text,
            verification_id=verification.id,
            output_text=(
                "Verification completed without findings."
                if not findings
                else f"Verification completed with {len(findings)} finding(s)."
            ),
            metadata=metadata,
        )
        await self.verifications.add(verification)
        await self.responses.add(response)
        return response, verification
