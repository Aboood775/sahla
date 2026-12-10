"""Thin enqueue interface so routes don't depend on arq directly (and tests can swap it)."""

from functools import lru_cache
from typing import Annotated, Any, Protocol

from fastapi import BackgroundTasks, Depends, Request

from app.config import get_settings


class Queue(Protocol):
    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None: ...


class ArqQueue:
    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None:
        await self._pool.enqueue_job(function, *args, _job_id=job_id)


@lru_cache
def _job_context() -> tuple[dict[str, Any], dict[str, Any]]:
    from app.workers.main import JOBS, build_context

    return build_context({}, redis=None), dict(JOBS)


class BackgroundQueue:
    """Serverless mode (e.g. Vercel): jobs run right after the response, in the same request.

    Starlette runs background tasks after the response is sent, before the invocation ends,
    so the webhook still answers fast. Duplicate deliveries are caught by the DB (unique
    wa_message_id), not by job ids.
    """

    def __init__(self, tasks: BackgroundTasks) -> None:
        self._tasks = tasks

    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None:
        ctx, jobs = _job_context()
        self._tasks.add_task(jobs[function], ctx, *args)


def get_queue(request: Request, tasks: BackgroundTasks) -> Queue:
    if get_settings().queue_backend == "background":
        return BackgroundQueue(tasks)
    queue: Queue | None = getattr(request.app.state, "queue", None)
    if queue is None:
        raise RuntimeError("Queue not initialised (is Redis running?)")
    return queue


QueueDep = Annotated[Queue, Depends(get_queue)]
