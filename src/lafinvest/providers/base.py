from typing import Protocol

from lafinvest.domain.models import EvidenceSource


class EvidenceProviderError(RuntimeError):
    code = "evidence_provider_error"


class EvidenceProviderUnavailableError(EvidenceProviderError):
    code = "evidence_provider_unavailable"


class EvidenceNotFoundError(EvidenceProviderError):
    code = "evidence_not_found"


class InvalidEvidenceReferenceError(EvidenceProviderError):
    code = "invalid_evidence_reference"


class EvidenceProvider(Protocol):
    name: str

    async def resolve(self, source: EvidenceSource) -> EvidenceSource: ...
