"""Thin enqueue interface so routes don't depend on arq directly (and tests can swap it)."""

from typing import Annotated, Any, Protocol

from fastapi import Depends, Request


class Queue(Protocol):
    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None: ...


class ArqQueue:
    def __init__(self, pool: Any) -> None:
        self._pool = pool

    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None:
        await self._pool.enqueue_job(function, *args, _job_id=job_id)


def get_queue(request: Request) -> Queue:
    queue: Queue | None = getattr(request.app.state, "queue", None)
    if queue is None:
        raise RuntimeError("Queue not initialised (is Redis running?)")
    return queue


QueueDep = Annotated[Queue, Depends(get_queue)]
