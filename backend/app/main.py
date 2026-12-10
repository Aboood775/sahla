"""FastAPI application entrypoint."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from arq import create_pool
from arq.connections import RedisSettings
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    analytics,
    businesses,
    catalog,
    health,
    inbox,
    knowledge,
    playground,
    slots,
    whatsapp,
)
from app.config import get_settings
from app.webhooks import whatsapp as whatsapp_webhook
from app.workers.inline import InlineQueue
from app.workers.queue import ArqQueue

log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    pool = None
    inline: InlineQueue | None = None
    if settings.app_env != "test" and settings.queue_backend == "inline":
        from app.workers.main import JOBS, build_context

        inline = InlineQueue(build_context({}, redis=None), JOBS)
        app.state.queue = inline
    elif settings.app_env != "test" and settings.queue_backend == "arq":
        try:
            pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
            app.state.queue = ArqQueue(pool)
        except OSError as exc:
            # The API still serves reads; uploads return 500 until Redis is reachable.
            log.warning("Redis unavailable (%s): background jobs disabled", exc)
    yield
    if inline is not None:
        await inline.drain()
    if pool is not None:
        await pool.aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=settings.cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    for module in (
        health,
        businesses,
        catalog,
        slots,
        knowledge,
        playground,
        inbox,
        analytics,
        whatsapp,
        whatsapp_webhook,
    ):
        app.include_router(module.router)
    return app


app = create_app()
