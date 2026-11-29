"""The crawl workers: fetch one page, validate it, retry or save. One Crawler per run."""
import asyncio
import time
from typing import Optional

import httpx

from app.crawl_service import repo
from app.crawl_service import validate as V
from app.crawl_service.rate_limit import RateLimiter, backoff, retry_after

# 429s don't count as attempts. Each page gets 2 rounds of 4: the second comes after everything else is done (or on
# the next start, if we're killed first), so a bad patch has time to pass. With the mock's ~6.9% random failures, one
# round loses a whole search in about 4% of full crawls; two rounds make that about 1 in a million. A page that always
# fails costs at most 8 requests, however often we restart.
ATTEMPTS_PER_ROUND = 4
MAX_ATTEMPTS = 2 * ATTEMPTS_PER_ROUND   # in total, across runs; --retry-failed starts again from 0
MAX_RATE_LIMITED = 30     # 429s tolerated per job before we leave it for the next run
REFERENCE_ATTEMPTS = 10
TIMEOUT = httpx.Timeout(connect=3.0, read=12.0, write=5.0, pool=30.0)  # read > the 8s slow store


class Crawler:
    def __init__(self, client: httpx.AsyncClient, run_id: int, rps: float, workers: int):
        self.client, self.run_id, self.workers = client, run_id, workers
        self.limiter = RateLimiter(rps)
        self.queue: "asyncio.Queue" = asyncio.Queue()
        self.stats = {"requests": 0, "429": 0, "done": 0, "failed": 0, "rejected": 0, "retries": 0}
        self.stopping = False

    async def get(self, path: str, params: Optional[dict] = None):
        """Rate-limited GET. Returns (response or None on timeout/connection error, elapsed ms)."""
        await self.limiter.acquire()
        self.stats["requests"] += 1
        t0 = time.monotonic()
        try:
            r = await self.client.get(path, params=params)
            return r, int((time.monotonic() - t0) * 1000)
        except (httpx.TimeoutException, httpx.TransportError):
            return None, int((time.monotonic() - t0) * 1000)

    async def get_reference(self, path: str, key: str) -> list:
        """/v1/stores, /v1/keywords: must succeed and be non-empty, or the crawl can't start."""
        for attempt in range(1, REFERENCE_ATTEMPTS + 1):
            r, _ = await self.get(path)
            if r is not None and r.status_code == 200:
                try:
                    items = r.json().get(key)
                    if isinstance(items, list) and items:
                        return items
                except ValueError:
                    pass
            if r is not None and r.status_code == 429:
                self.limiter.pause(retry_after(r))
            else:
                await asyncio.sleep(backoff(attempt))
        raise SystemExit("could not fetch %s after %d attempts" % (path, REFERENCE_ATTEMPTS))

    async def run_job(self, k, attempts_so_far: int):
        store, kw, day, page = k
        params = {"store": store, "keyword": kw, "day": day, "page": page}
        repo.claim(k, self.run_id)
        attempt, limited = attempts_so_far, 0
        round_start = attempt - attempt % ATTEMPTS_PER_ROUND
        round_end = min(round_start + ATTEMPTS_PER_ROUND, MAX_ATTEMPTS)
        last_http, v = None, None
        while not self.stopping:
            r, ms = await self.get("/v1/search", params)
            http = r.status_code if r is not None else None
            body = r.text if r is not None else None
            v = V.classify(store, kw, day, page, http, body)
            last_http = http

            if v.outcome == V.RATE_LIMITED:
                self.stats["429"] += 1
                limited += 1
                self.limiter.pause(retry_after(r))
                if limited >= MAX_RATE_LIMITED:
                    break
                continue  # 429 is our pacing problem, not an attempt

            attempt += 1
            if v.accepted:
                for nk in repo.save_success(k, self.run_id, attempt, http, ms, body, v):
                    self.queue.put_nowait((nk, 0))
                self.stats["done"] += 1
                return

            repo.log_attempt(k, self.run_id, attempt, http, v.outcome, ms, body)
            if v.outcome not in V.RETRYABLE or attempt >= round_end:
                break
            self.stats["retries"] += 1
            await asyncio.sleep(backoff(attempt - round_start))   # each round starts with short waits

        if v is None or (self.stopping and not v.accepted) or v.outcome == V.RATE_LIMITED:
            # Interrupted, or throttled out: not a verdict on the page. Leave it for the next run.
            repo.save_failure(k, self.run_id, attempt, last_http, v.outcome if v else "stopped",
                              "pending", v.total if v else None)
            return
        status = "rejected" if v.outcome in V.REJECT_OUTCOMES else "failed"
        detail = v.outcome + (": " + v.detail if v.detail else "")
        repo.save_failure(k, self.run_id, attempt, last_http, detail[:300], status, v.total)
        self.stats[status] += 1

    async def worker(self):
        while True:
            k, attempts = await self.queue.get()
            try:
                if not self.stopping:
                    await self.run_job(k, attempts)
            except Exception as e:  # one bad job must not kill the crawl
                print("  ! job %s crashed: %r" % (k, e))
                repo.save_failure(k, self.run_id, attempts, None, "crash: %r" % e, "pending")
            finally:
                self.queue.task_done()

    async def progress(self):
        t0 = time.monotonic()
        while True:
            await asyncio.sleep(5)
            el = time.monotonic() - t0
            s = self.stats
            print("  %4ds  done=%d failed=%d rejected=%d queued=%d  req=%d (%.1f/s) 429=%d retries=%d"
                  % (el, s["done"], s["failed"], s["rejected"], self.queue.qsize(), s["requests"],
                     s["requests"] / el, s["429"], s["retries"]))
