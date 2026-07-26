from datetime import datetime
from typing import Protocol
from uuid import uuid4

from lafinvest.application.verification import VerificationEngine
from lafinvest.domain.models import (
    CheckType,
    EvidenceSource,
    Response,
    Verification,
    VerificationStatus,
)
from lafinvest.providers.registry import EvidenceResolver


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
        engine: VerificationEngine | None = None,
        evidence_resolver: EvidenceResolver | None = None,
    ) -> None:
        self.responses = responses
        self.verifications = verifications
        self.engine = engine or VerificationEngine()
        self.evidence_resolver = evidence_resolver or EvidenceResolver()

    async def create(
        self,
        *,
        model: str,
        input_text: str,
        checks: tuple[CheckType, ...],
        policy: str,
        sources: tuple[EvidenceSource, ...],
        as_of: datetime,
        metadata: dict[str, str],
    ) -> tuple[Response, Verification]:
        resolved_sources = await self.evidence_resolver.resolve_all(sources)
        verification = self.engine.verify(
            verification_id=new_id("ver"),
            checks=checks,
            policy=policy,
            sources=resolved_sources,
            as_of=as_of,
            finding_id_factory=new_id,
        )
        response = Response(
            id=new_id("resp"),
            model=model,
            input_text=input_text,
            verification_id=verification.id,
            output_text=self._output_text(verification),
            metadata=metadata,
        )
        await self.verifications.add(verification)
        await self.responses.add(response)
        return response, verification

    @staticmethod
    def _output_text(verification: Verification) -> str:
        if verification.status is VerificationStatus.PASSED:
            return "요청된 검증을 완료했으며 확인된 문제는 없습니다."
        if verification.status is VerificationStatus.FAILED:
            return "검증 결과 중대한 문제가 발견되었습니다."
        if verification.status is VerificationStatus.WARNING:
            return "검증은 완료됐지만 확인이 필요한 경고가 있습니다."
        return (
            "현재 연결된 데이터와 엔진만으로는 요청된 검증을 "
            "완료할 수 없습니다."
        )
