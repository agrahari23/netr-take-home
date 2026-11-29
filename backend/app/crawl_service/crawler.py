"""QuickShelf crawler. Resumable and idempotent: kill it any time and run it again.

    python -m app.crawl_service.crawler                     # crawl everything not done yet
    python -m app.crawl_service.crawler --retry-failed      # also start failed/rejected pages again from 0 attempts
    python -m app.crawl_service.crawler --start 2026-11-10 --end 2026-11-14

How it stays correct:
  * Queue lives in SQLite (crawl_jobs). Only page 1 is seeded; later pages are added from `total`.
  * A page's rows + its 'done' mark are one transaction, so a kill mid-write loses nothing and
    duplicates nothing. On start, any 'in_progress' job (killed mid-request) goes back to 'pending'.
  * Client-side rate limit below the server's, plus a global pause when any request gets a 429.
  * Every 200 is validated (validate.classify) before it's trusted: missing `total` = soft failure,
    wrong store/keyword/day/page = rejected, row count must match `total`.
  * Pages that fail for a temporary reason (5xx, timeout, soft failure, bad JSON) get a second round of attempts
    at the end of the run, or on the next start if this run is killed first.
  * Retries are capped across restarts. A page that never succeeds (e.g. persistent 502) ends as 'failed' and the
    checks step reports it as unmeasured. It is never stored as zero.
"""
import argparse
import asyncio
import os
import signal
from datetime import date, timedelta

import httpx

from app.config.db import init_db
from app.crawl_service import repo
from app.crawl_service.worker import MAX_ATTEMPTS, TIMEOUT, Crawler

BASE_URL = os.getenv("QUICKSHELF_URL", "http://127.0.0.1:8765")
DEFAULT_START, DEFAULT_END = "2026-11-01", "2026-11-14"  # the API has no 'days' endpoint


def day_range(start: str, end: str):
    d0, d1 = date.fromisoformat(start), date.fromisoformat(end)
    return [(d0 + timedelta(days=i)).isoformat() for i in range((d1 - d0).days + 1)]


async def crawl(client: httpx.AsyncClient, start: str = DEFAULT_START, end: str = DEFAULT_END,
                workers: int = 6, rps: float = 10.0, retry_failed: bool = False,
                handle_signals: bool = False) -> dict:
    """One crawl run against `client` (real server, or a fake transport in tests).
    Returns {"run_id", "status", "stats"}."""
    init_db()
    run_id = repo.start_run()
    c = Crawler(client, run_id, rps, workers)

    if handle_signals:
        def stop():
            if not c.stopping:
                print("\n  stopping: finishing in-flight requests, nothing is lost (Ctrl+C again to force)")
                c.stopping = True
            else:
                raise KeyboardInterrupt
        try:
            loop = asyncio.get_running_loop()
            loop.add_signal_handler(signal.SIGINT, stop)
            loop.add_signal_handler(signal.SIGTERM, stop)
        except NotImplementedError:
            pass

    try:
        r = await client.get("/health")
        r.raise_for_status()
    except Exception as e:
        repo.finish_run(run_id, "interrupted", 0)
        raise SystemExit("QuickShelf not reachable at %s (%r). Start it: python quickshelf_mock.py" % (client.base_url, e))

    stores = await c.get_reference("/v1/stores", "stores")
    keywords = await c.get_reference("/v1/keywords", "keywords")
    repo.upsert_reference(stores, keywords)
    days = day_range(start, end)
    recovered = repo.recover_and_seed([s["store_id"] for s in stores], [k["keyword"] for k in keywords],
                                      days, retry_failed=retry_failed)
    reopened = repo.reopen_temporary_failures(days, MAX_ATTEMPTS)   # left over from an earlier run
    jobs = [j for j in repo.pending_jobs() if start <= j[0][2] <= end]
    print("run %d: %d stores x %d keywords x %d days | %d jobs pending (%d recovered from a killed run, "
          "%d failed earlier and being retried) | %s"
          % (run_id, len(stores), len(keywords), len(days), len(jobs), recovered, reopened, repo.counts()))
    for j in jobs:
        c.queue.put_nowait(j)

    tasks = [asyncio.create_task(c.worker()) for _ in range(workers)]
    prog = asyncio.create_task(c.progress())
    status = "interrupted"
    try:
        await c.queue.join()
        # Second round. It can uncover new pages (page 1 worked this time), which get their own, so repeat until
        # nothing is left. This always ends: every pass uses up attempts, and they're capped.
        while not c.stopping:
            again = repo.reopen_temporary_failures(days, MAX_ATTEMPTS)
            if not again:
                break
            print("  retrying %d pages that failed for a temporary reason" % again)
            c.stats["failed"] -= again      # not final yet: each is counted again if it still fails
            for j in repo.pending_jobs():
                if start <= j[0][2] <= end:
                    c.queue.put_nowait(j)
            await c.queue.join()
        left = repo.counts()
        unfinished = left.get("pending", 0) + left.get("in_progress", 0)
        status = "interrupted" if (c.stopping or unfinished) else "finished"
    finally:
        for t in tasks + [prog]:
            t.cancel()
        repo.finish_run(run_id, status, c.stats["requests"])
        print("run %d %s: %s | queue now %s" % (run_id, status, c.stats, repo.counts()))
    return {"run_id": run_id, "status": status, "stats": dict(c.stats)}


async def main_async(a):
    limits = httpx.Limits(max_connections=a.workers, max_keepalive_connections=a.workers)
    async with httpx.AsyncClient(base_url=a.base_url, timeout=TIMEOUT, limits=limits) as client:
        await crawl(client, a.start, a.end, a.workers, a.rps, a.retry_failed, handle_signals=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base-url", default=BASE_URL)
    ap.add_argument("--start", default=DEFAULT_START)
    ap.add_argument("--end", default=DEFAULT_END)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rps", type=float, default=10.0, help="client-side cap, below the server's ~12/s")
    ap.add_argument("--retry-failed", action="store_true", help="start failed/rejected pages again from 0 attempts")
    a = ap.parse_args()
    try:
        asyncio.run(main_async(a))
    except KeyboardInterrupt:
        # Forced stop: in_progress jobs are recovered on the next start; finish_run already ran in finally.
        print("forced stop; run again to resume")


if __name__ == "__main__":
    main()
