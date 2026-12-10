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
