"""File storage for uploaded knowledge documents (Supabase Storage, or local disk for dev)."""

import asyncio
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

import httpx

from app.config import Settings, get_settings


class StorageError(RuntimeError):
    pass


class Storage(Protocol):
    async def upload(self, path: str, data: bytes, content_type: str) -> None: ...
    async def download(self, path: str) -> bytes: ...
    async def delete(self, path: str) -> None: ...


class SupabaseStorage:
    """Supabase Storage REST API, authenticated with the project's secret key (server only)."""

    def __init__(self, base_url: str, secret_key: str, bucket: str) -> None:
        self._base = f"{base_url.rstrip('/')}/storage/v1"
        self._bucket = bucket
        self._headers = {"apikey": secret_key, "Authorization": f"Bearer {secret_key}"}

    def _url(self, path: str) -> str:
        return f"{self._base}/object/{self._bucket}/{quote(path)}"

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                self._url(path),
                content=data,
                headers={**self._headers, "Content-Type": content_type, "x-upsert": "true"},
            )
        if response.status_code >= 400:
            raise StorageError(f"upload failed ({response.status_code})")

    async def download(self, path: str) -> bytes:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(self._url(path), headers=self._headers)
        if response.status_code >= 400:
            raise StorageError(f"download failed ({response.status_code})")
        return response.content

    async def delete(self, path: str) -> None:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(
                "DELETE",
                f"{self._base}/object/{self._bucket}",
                json={"prefixes": [path]},
                headers=self._headers,
            )
        if response.status_code >= 400:
            raise StorageError(f"delete failed ({response.status_code})")


class LocalStorage:
    """Writes under a local folder. For development without Supabase credentials."""

    def __init__(self, root: str) -> None:
        self._root = Path(root).resolve()

    def _file(self, path: str) -> Path:
        target = (self._root / path).resolve()
        if not target.is_relative_to(self._root):
            raise StorageError("invalid path")
        return target

    async def upload(self, path: str, data: bytes, content_type: str) -> None:
        target = self._file(path)
        await asyncio.to_thread(target.parent.mkdir, parents=True, exist_ok=True)
        await asyncio.to_thread(target.write_bytes, data)

    async def download(self, path: str) -> bytes:
        try:
            return await asyncio.to_thread(self._file(path).read_bytes)
        except FileNotFoundError as exc:
            raise StorageError("not found") from exc

    async def delete(self, path: str) -> None:
        await asyncio.to_thread(self._file(path).unlink, missing_ok=True)


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "local":
        return LocalStorage(settings.local_storage_dir)
    if not (settings.supabase_url and settings.supabase_secret_key):
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY are required for Supabase Storage")
    return SupabaseStorage(
        settings.supabase_url, settings.supabase_secret_key, settings.storage_bucket
    )


@lru_cache
def get_storage() -> Storage:
    return build_storage(get_settings())
