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
