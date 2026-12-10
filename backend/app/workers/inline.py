"""In-process job queue for single-instance free hosting (no Redis, no separate worker).

Jobs run as asyncio tasks inside the API process. Trade-off: a job in flight is lost if the
process restarts, which is acceptable for a free-tier MVP (use QUEUE_BACKEND=arq to scale).
"""

import asyncio
import logging
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from typing import Any

log = logging.getLogger(__name__)

JobFn = Callable[..., Awaitable[Any]]
RECENT_JOB_IDS = 5000


class InlineQueue:
    def __init__(self, ctx: dict[str, Any], functions: dict[str, JobFn]) -> None:
        self._ctx = ctx
        self._functions = functions
        self._tasks: set[asyncio.Task[Any]] = set()
        self._seen: OrderedDict[str, None] = OrderedDict()

    async def enqueue(self, function: str, *args: Any, job_id: str | None = None) -> None:
        if job_id is not None:
            if job_id in self._seen:
                return  # duplicate delivery (e.g. Meta webhook retry)
            self._seen[job_id] = None
            if len(self._seen) > RECENT_JOB_IDS:
                self._seen.popitem(last=False)
        fn = self._functions[function]
        task = asyncio.create_task(self._run(function, fn, args))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _run(self, name: str, fn: JobFn, args: tuple[Any, ...]) -> None:
        try:
            await fn(self._ctx, *args)
        except Exception:
            log.exception("inline job %s failed", name)

    async def drain(self, grace_seconds: float = 20.0) -> None:
        """Give running jobs a chance to finish on shutdown."""
        if self._tasks:
            await asyncio.wait(set(self._tasks), timeout=grace_seconds)
