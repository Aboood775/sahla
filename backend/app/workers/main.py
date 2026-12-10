"""arq worker. Run: uv run arq app.workers.main.WorkerSettings"""

import logging
import uuid
from typing import Any, ClassVar

from arq.connections import RedisSettings

from app.config import get_settings
from app.core.db import get_sessionmaker
from app.llm.embeddings import get_embeddings
from app.rag.ingest import ingest_document
from app.rag.storage import get_storage

logging.basicConfig(level=get_settings().log_level)


async def startup(ctx: dict[str, Any]) -> None:
    ctx["settings"] = get_settings()
    ctx["sessionmaker"] = get_sessionmaker()
    ctx["storage"] = get_storage()
    ctx["embeddings"] = get_embeddings()


async def ingest_document_task(ctx: dict[str, Any], document_id: str) -> str | None:
    status = await ingest_document(
        uuid.UUID(document_id),
        sessionmaker=ctx["sessionmaker"],
        storage=ctx["storage"],
        embeddings=ctx["embeddings"],
        settings=ctx["settings"],
    )
    return status.value if status else None


class WorkerSettings:
    functions: ClassVar[list[Any]] = [ingest_document_task]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 5
    job_timeout = 300
