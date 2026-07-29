import asyncio
import hashlib
from pathlib import Path

from lafinvest.storage.snapshots import (
    InMemoryContentAddressedStore,
    LocalContentAddressedStore,
)


def test_in_memory_store_deduplicates_by_content_hash() -> None:
    async def run() -> None:
        store = InMemoryContentAddressedStore()
        first = await store.put(
            b"same-content",
            media_type="text/plain",
        )
        second = await store.put(
            b"same-content",
            media_type="text/plain",
        )

        assert first == second
        assert len(store.objects) == 1

    asyncio.run(run())


def test_local_store_writes_content_addressed_snapshot(
    tmp_path: Path,
) -> None:
    async def run() -> None:
        content = b"filing-content"
        digest = hashlib.sha256(content).hexdigest()
        store = LocalContentAddressedStore(tmp_path)

        reference = await store.put(
            content,
            media_type="text/plain",
        )
        stored = tmp_path / "sha256" / digest[:2] / digest

        assert stored.read_bytes() == content
        assert reference.content_hash == f"sha256:{digest}"
        assert reference.uri == f"snapshot://sha256/{digest}"
        assert reference.size_bytes == len(content)
        assert reference.media_type == "text/plain"

    asyncio.run(run())
