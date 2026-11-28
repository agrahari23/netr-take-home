"""Pacing: client-side rate limit, retry backoff, and Retry-After parsing."""
import asyncio
import random
import time

import httpx


class RateLimiter:
    """Client-side token bucket + a shared 'everyone pause' for server 429s.
    Kept below the server's limit so 429s are rare; when one happens, ALL workers wait."""

    def __init__(self, rps: float):
        self.rate, self.tokens, self.t = rps, 1.0, time.monotonic()
        self.pause_until = 0.0
        self.lock = asyncio.Lock()

    async def acquire(self):
        async with self.lock:
            while True:
                now = time.monotonic()
                if now < self.pause_until:
                    await asyncio.sleep(self.pause_until - now)
                    continue
                self.tokens = min(1.0, self.tokens + (now - self.t) * self.rate)  # burst 1 = smooth
                self.t = now
                if self.tokens >= 1:
                    self.tokens -= 1
                    return
                await asyncio.sleep((1 - self.tokens) / self.rate)

    def pause(self, seconds: float):
        self.pause_until = max(self.pause_until, time.monotonic() + seconds)


def backoff(attempt: int) -> float:
    """Exponential with jitter: ~0.5s, 1s, 2s, 4s, capped at 8s."""
    return min(8.0, 0.5 * 2 ** (attempt - 1)) + random.uniform(0, 0.3)


def retry_after(resp: httpx.Response) -> float:
    try:
        return max(0.5, float(resp.headers.get("Retry-After", "1")))
    except ValueError:
        return 1.0
