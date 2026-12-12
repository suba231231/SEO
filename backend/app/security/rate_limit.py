import time
from collections import defaultdict, deque
from fastapi import HTTPException, status
import redis.asyncio as aioredis


class RateLimiter:
    """Sliding-window rate limiter using Redis with an in-memory fallback."""

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis_url = redis_url
        self._redis: aioredis.Redis | None = None
        self._local_buckets: dict[str, deque[float]] = defaultdict(deque)

    async def _get_redis(self) -> aioredis.Redis | None:
        if not self._redis_url:
            return None
        if self._redis is None:
            self._redis = aioredis.from_url(
                self._redis_url, socket_connect_timeout=0.5, socket_timeout=0.5
            )
        return self._redis

    async def check_rate_limit(
        self, key: str, limit: int, window_seconds: int = 60
    ) -> None:
        client = await self._get_redis()
        if client is not None:
            try:
                redis_key = f"rl:{key}"
                count = await client.incr(redis_key)
                if count == 1:
                    await client.expire(redis_key, window_seconds)
                if count > limit:
                    ttl = await client.ttl(redis_key)
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="Too many requests. Please try again later.",
                        headers={"Retry-After": str(max(ttl, 1))},
                    )
                return
            except HTTPException:
                raise
            except Exception:
                # Fallback to local memory if Redis is unavailable
                pass

        now = time.monotonic()
        bucket = self._local_buckets[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(int(bucket[0] + window_seconds - now) + 1, 1)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)

    def reset_local(self) -> None:
        self._local_buckets.clear()
