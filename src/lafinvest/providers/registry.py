from dataclasses import replace

from lafinvest.domain.models import EvidenceSource, SourceResolutionStatus
from lafinvest.providers.base import EvidenceProvider, EvidenceProviderError


class EvidenceResolver:
    def __init__(
        self,
        providers: tuple[EvidenceProvider, ...] = (),
        managed_provider_names: frozenset[str] = frozenset({"sec_edgar"}),
    ) -> None:
        self._providers = {provider.name: provider for provider in providers}
        self._managed_provider_names = managed_provider_names

    async def resolve_all(
        self,
        sources: tuple[EvidenceSource, ...],
    ) -> tuple[EvidenceSource, ...]:
        resolved: list[EvidenceSource] = []
        for source in sources:
            resolved.append(await self.resolve(source))
        return tuple(resolved)

    async def resolve(self, source: EvidenceSource) -> EvidenceSource:
        if source.content_hash is not None:
            return source

        provider = self._providers.get(source.provider)
        if provider is None:
            if source.published_at is not None:
                return source
            if source.provider in self._managed_provider_names:
                return replace(
                    source,
                    resolution_status=SourceResolutionStatus.UNAVAILABLE,
                    resolution_error="provider_not_configured",
                )
            return source

        try:
            return await provider.resolve(source)
        except EvidenceProviderError as exc:
            return replace(
                source,
                resolution_status=SourceResolutionStatus.UNAVAILABLE,
                resolution_error=exc.code,
            )
