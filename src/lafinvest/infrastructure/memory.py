import asyncio

from lafinvest.domain.models import Response, Verification


class InMemoryResponseRepository:
    def __init__(self) -> None:
        self._items: dict[str, Response] = {}
        self._lock = asyncio.Lock()

    async def add(self, response: Response) -> None:
        async with self._lock:
            self._items[response.id] = response

    async def get(self, response_id: str) -> Response | None:
        return self._items.get(response_id)


class InMemoryVerificationRepository:
    def __init__(self) -> None:
        self._items: dict[str, Verification] = {}
        self._lock = asyncio.Lock()

    async def add(self, verification: Verification) -> None:
        async with self._lock:
            self._items[verification.id] = verification

    async def get(self, verification_id: str) -> Verification | None:
        return self._items.get(verification_id)
