import asyncio
import hashlib
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True, slots=True)
class SnapshotReference:
    content_hash: str
    uri: str
    size_bytes: int
    media_type: str | None = None


class SnapshotStore(Protocol):
    async def put(
        self,
        content: bytes,
        *,
        media_type: str | None = None,
    ) -> SnapshotReference: ...


class LocalContentAddressedStore:
    """개발 환경용 Local filesystem content-addressed store."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    async def put(
        self,
        content: bytes,
        *,
        media_type: str | None = None,
    ) -> SnapshotReference:
        return await asyncio.to_thread(self._put_sync, content, media_type)

    def _put_sync(
        self,
        content: bytes,
        media_type: str | None,
    ) -> SnapshotReference:
        digest = hashlib.sha256(content).hexdigest()
        relative_path = Path("sha256") / digest[:2] / digest
        target = self._root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)

        if not target.exists():
            file_descriptor, temporary_name = tempfile.mkstemp(
                prefix=f".{digest}.",
                suffix=".tmp",
                dir=target.parent,
            )
            temporary = Path(temporary_name)
            try:
                with os.fdopen(file_descriptor, "wb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
                if target.exists():
                    temporary.unlink(missing_ok=True)
                else:
                    os.replace(temporary, target)
            except BaseException:
                temporary.unlink(missing_ok=True)
                raise

        return SnapshotReference(
            content_hash=f"sha256:{digest}",
            uri=f"snapshot://sha256/{digest}",
            size_bytes=len(content),
            media_type=media_type,
        )


class InMemoryContentAddressedStore:
    """테스트와 Local injection을 위한 in-memory adapter."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def put(
        self,
        content: bytes,
        *,
        media_type: str | None = None,
    ) -> SnapshotReference:
        digest = hashlib.sha256(content).hexdigest()
        content_hash = f"sha256:{digest}"
        self.objects.setdefault(content_hash, content)
        return SnapshotReference(
            content_hash=content_hash,
            uri=f"snapshot://sha256/{digest}",
            size_bytes=len(content),
            media_type=media_type,
        )
