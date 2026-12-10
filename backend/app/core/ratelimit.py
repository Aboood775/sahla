"""Per-customer fixed-window rate limit backed by Redis."""

from typing import Any, Protocol


class RateLimiter(Protocol):
    async def allow(self, key: str) -> bool: ...


class RedisRateLimiter:
    def __init__(self, redis: Any, limit: int, window_seconds: int) -> None:
        self._redis = redis
        self._limit = limit
        self._window = window_seconds

    async def allow(self, key: str) -> bool:
        full_key = f"rl:{key}"
        count = await self._redis.incr(full_key)
        if count == 1:
            await self._redis.expire(full_key, self._window)
        return int(count) <= self._limit


class NoLimit:
    async def allow(self, key: str) -> bool:
        return True


class MemoryRateLimiter:
    """Single-process fixed window (inline queue mode)."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        import time

        self._clock = time.monotonic
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, tuple[float, int]] = {}

    async def allow(self, key: str) -> bool:
        now = self._clock()
        start, count = self._hits.get(key, (now, 0))
        if now - start >= self._window:
            start, count = now, 0
        count += 1
        self._hits[key] = (start, count)
        if len(self._hits) > 50_000:  # drop stale windows
            self._hits = {k: v for k, v in self._hits.items() if now - v[0] < self._window}
        return count <= self._limit
