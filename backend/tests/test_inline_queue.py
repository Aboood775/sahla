import asyncio
from typing import Any

from app.core.ratelimit import MemoryRateLimiter
from app.workers.inline import InlineQueue


async def test_inline_queue_runs_jobs_and_dedupes() -> None:
    seen: list[Any] = []

    async def job(ctx: dict[str, Any], value: int) -> None:
        await asyncio.sleep(0)
        seen.append((ctx["name"], value))

    async def boom(ctx: dict[str, Any]) -> None:
        raise RuntimeError("job failure must not crash the queue")

    queue = InlineQueue({"name": "ctx"}, {"job": job, "boom": boom})
    await queue.enqueue("job", 1, job_id="wa:1")
    await queue.enqueue("job", 1, job_id="wa:1")  # Meta retry: ignored
    await queue.enqueue("job", 2)
    await queue.enqueue("boom")
    await queue.drain()
    assert sorted(seen) == [("ctx", 1), ("ctx", 2)]


async def test_memory_rate_limiter() -> None:
    limiter = MemoryRateLimiter(limit=2, window_seconds=60)
    assert [await limiter.allow("a") for _ in range(3)] == [True, True, False]
    assert await limiter.allow("b")


async def test_background_queue_schedules_on_request_tasks(monkeypatch: Any) -> None:
    from fastapi import BackgroundTasks

    from app.workers import queue as queue_module

    ran: list[Any] = []

    async def job(ctx: dict[str, Any], value: int) -> None:
        ran.append((ctx["k"], value))

    monkeypatch.setattr(queue_module, "_job_context", lambda: ({"k": "ctx"}, {"job": job}))
    tasks = BackgroundTasks()
    await queue_module.BackgroundQueue(tasks).enqueue("job", 7, job_id="x")
    assert ran == []  # nothing runs until the response is sent
    await tasks()
    assert ran == [("ctx", 7)]
