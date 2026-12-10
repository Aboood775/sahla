"""arq worker. Run: uv run arq app.workers.main.WorkerSettings"""

import logging
import uuid
from typing import Any, ClassVar

from arq.connections import RedisSettings

from app.config import get_settings
from app.core.db import get_sessionmaker
from app.core.ratelimit import MemoryRateLimiter, RateLimiter, RedisRateLimiter
from app.llm.chat import get_chat
from app.llm.embeddings import get_embeddings
from app.rag.ingest import ingest_document
from app.rag.storage import get_storage
from app.whatsapp.inbound import Inbound
from app.whatsapp.processing import Deps, default_sender_factory, process_inbound
from app.workers.inline import JobFn

logging.basicConfig(level=get_settings().log_level)


def build_context(ctx: dict[str, Any], redis: Any | None) -> dict[str, Any]:
    """Shared job context for the arq worker and the in-process queue."""
    settings = get_settings()
    limiter: RateLimiter = (
        RedisRateLimiter(redis, settings.rate_limit_messages, settings.rate_limit_window_seconds)
        if redis is not None
        else MemoryRateLimiter(settings.rate_limit_messages, settings.rate_limit_window_seconds)
    )
    ctx["settings"] = settings
    ctx["sessionmaker"] = get_sessionmaker()
    ctx["storage"] = get_storage()
    ctx["embeddings"] = get_embeddings()
    ctx["wa_deps"] = Deps(
        sessionmaker=ctx["sessionmaker"],
        chat=get_chat(),
        embeddings=ctx["embeddings"],
        settings=settings,
        sender_factory=default_sender_factory(settings),
        limiter=limiter,
    )
    return ctx


async def startup(ctx: dict[str, Any]) -> None:
    build_context(ctx, ctx["redis"])


async def ingest_document_task(ctx: dict[str, Any], document_id: str) -> str | None:
    status = await ingest_document(
        uuid.UUID(document_id),
        sessionmaker=ctx["sessionmaker"],
        storage=ctx["storage"],
        embeddings=ctx["embeddings"],
        settings=ctx["settings"],
    )
    return status.value if status else None


async def process_whatsapp_message(ctx: dict[str, Any], message: dict[str, Any]) -> str:
    return await process_inbound(Inbound.model_validate(message), ctx["wa_deps"])


JOBS: dict[str, JobFn] = {
    "ingest_document_task": ingest_document_task,
    "process_whatsapp_message": process_whatsapp_message,
}


class WorkerSettings:
    functions: ClassVar[list[Any]] = [ingest_document_task, process_whatsapp_message]
    on_startup = startup
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 5
    job_timeout = 300
