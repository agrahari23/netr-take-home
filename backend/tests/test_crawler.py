"""Crawler behaviour against a fake QuickShelf (no network, no real sleeps).

Fixture: one store (S1), one keyword (protein bar), one day, 10 results -> page 1 (8 rows) + page 2 (2 rows).
So a clean crawl makes exactly 2 search calls. MAX_ATTEMPTS = 4 non-429 attempts per page.
"""
import httpx
import pytest
from sqlalchemy import func, select

from app.config.db import session_scope
from app.crawl_service.worker import MAX_ATTEMPTS
from app.models import CrawlJob, CrawlRun, RawResponse, SerpResult
from tests.conftest import run_crawl
from tests.fake_quickshelf import FakeQuickShelf, row

DAY = "2026-11-01"
P1 = ("S1", "protein bar", DAY, 1)
P2 = ("S1", "protein bar", DAY, 2)
STORES = [{"store_id": "S1", "name": "Alpha", "city": "Bengaluru", "lat": 1.0, "lng": 2.0}]
KEYWORDS = {"protein bar": 3000}
SERP = [row("X%d" % i, "Peakfuel" if i % 3 == 0 else "Brawn", sponsored=i in (1, 5)) for i in range(1, 11)]


def fake():
    return FakeQuickShelf(STORES, KEYWORDS, {("S1", "protein bar", DAY): SERP})


def job(key):
    with session_scope() as s:
        j = s.get(CrawlJob, key)
        return None if j is None else {"status": j.status, "attempts": j.attempts, "last_error": j.last_error,
                                       "last_http": j.last_http, "total": j.total_reported}


def stored_positions():
    with session_scope() as s:
        return sorted(p for (p,) in s.execute(select(SerpResult.position)).all())


def outcomes(key):
    with session_scope() as s:
        return [o for (o,) in s.execute(select(RawResponse.outcome).where(
            RawResponse.store_id == key[0], RawResponse.keyword == key[1], RawResponse.day == key[2],
            RawResponse.page == key[3]).order_by(RawResponse.raw_id)).all()]


# ----------------------------------------------------------------------------- baseline

def test_clean_crawl_fetches_pages_from_total(db, fast_retries):
    f = fake()
    r = run_crawl(f, DAY, DAY)
    assert r["status"] == "finished"
    # total = 10 -> ceil(10 / 8) = 2 pages, one call each.
    assert f.calls == [P1, P2]
    assert stored_positions() == list(range(1, 11))


# ----------------------------------------------------------------------------- soft failure

def test_soft_failure_is_retried_not_stored_as_empty(db, fast_retries):
    """200 + results [] + no `total` is a failure in disguise: retry it, never record it as 'no results'.
    Its has_next=false must not stop pagination either: pages come from the real response's total."""
    f = fake()
    f.script(P1, [FakeQuickShelf.soft_empty, FakeQuickShelf.soft_empty])   # 3rd call is the real page
    run_crawl(f, DAY, DAY)
    # 2 soft failures + 1 good = 3 calls on page 1, then page 2 once.
    assert f.attempts(P1) == 3 and f.attempts(P2) == 1
    assert job(P1)["status"] == "done" and job(P1)["attempts"] == 3 and job(P1)["total"] == 10
    assert outcomes(P1) == ["soft_empty", "soft_empty", "ok"]
    assert stored_positions() == list(range(1, 11))


def test_soft_failure_that_never_recovers_ends_failed_not_empty(db, fast_retries):
    f = fake()
    f.always(P1, FakeQuickShelf.soft_empty)
    run_crawl(f, DAY, DAY)
    assert f.attempts(P1) == MAX_ATTEMPTS
    j = job(P1)
    # Failed (unmeasured) with total unknown, NOT done with total 0 (which would mean "no results").
    assert j["status"] == "failed" and j["total"] is None and j["last_error"].startswith("soft_empty")
    assert stored_positions() == []
    assert job(P2) is None          # page 2 never queued: we don't know it exists


# ----------------------------------------------------------------------------- rate limiting

def test_429_does_not_count_as_an_attempt(db, fast_retries):
    """5 x 429, then 3 x 500, then OK. If 429s counted, the job would hit MAX_ATTEMPTS (4) and fail.
    Counted attempts = 3 (500s) + 1 (ok) = 4 = MAX_ATTEMPTS -> still succeeds."""
    f = fake()
    f.script(P1, [FakeQuickShelf.rate_limited()] * 5 + [FakeQuickShelf.status(500)] * 3)
    r = run_crawl(f, DAY, DAY)
    assert f.attempts(P1) == 5 + 3 + 1
    assert job(P1)["status"] == "done"
    assert job(P1)["attempts"] == 4
    assert r["stats"]["429"] == 5
    # 429s aren't logged as attempts either: 3 x http_5xx then ok.
    assert outcomes(P1) == ["http_5xx"] * 3 + ["ok"]


# ----------------------------------------------------------------------------- permanent errors

def test_400_is_not_retried(db, fast_retries):
    f = fake()
    f.always(P1, FakeQuickShelf.status(400))
    run_crawl(f, DAY, DAY)
    assert f.attempts(P1) == 1
    j = job(P1)
    assert j["status"] == "failed" and j["last_http"] == 400 and j["last_error"].startswith("http_4xx")


def test_persistent_502_gives_up_after_max_attempts_and_keeps_page1(db, fast_retries):
    """The '502 on pages 2-3' pattern: retry up to MAX_ATTEMPTS, then mark failed; page 1 is kept."""
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    r = run_crawl(f, DAY, DAY)
    assert r["status"] == "finished"                      # finished = nothing left to try, not 'all succeeded'
    assert f.attempts(P2) == MAX_ATTEMPTS
    assert job(P1)["status"] == "done" and job(P2)["status"] == "failed"
    assert stored_positions() == list(range(1, 9))        # first screen intact


def test_timeout_is_retried(db, fast_retries):
    f = fake()
    calls = {"n": 0}
    real = f.handler

    def flaky(request):
        if request.url.path == "/v1/search" and request.url.params.get("page") == "1" and calls["n"] == 0:
            calls["n"] += 1
            raise httpx.ReadTimeout("simulated slow store", request=request)
        return real(request)
    f.handler = flaky
    run_crawl(f, DAY, DAY)
    assert job(P1)["status"] == "done" and job(P1)["attempts"] == 2
    assert outcomes(P1) == ["timeout", "ok"]


# ----------------------------------------------------------------------------- wrong data

def test_store_mismatch_is_rejected_and_nothing_stored(db, fast_retries):
    f = fake()
    f.always(P1, FakeQuickShelf.moved("S9", [row("GH1", "Ghost")]))
    run_crawl(f, DAY, DAY)
    j = job(P1)
    assert j["status"] == "rejected" and "echo_mismatch" in j["last_error"] and "S9" in j["last_error"]
    assert stored_positions() == []


# ----------------------------------------------------------------------------- idempotency / resume

def _row_count():
    with session_scope() as s:
        return s.execute(select(func.count()).select_from(SerpResult)).scalar()


def test_running_twice_produces_no_duplicates_and_no_refetch(db, fast_retries):
    f = fake()
    run_crawl(f, DAY, DAY)
    assert _row_count() == 10 and len(f.calls) == 2
    r2 = run_crawl(f, DAY, DAY)
    # Second run: everything is already done -> zero search calls, same 10 rows.
    assert len(f.calls) == 2
    assert _row_count() == 10
    assert r2["status"] == "finished"


def test_resume_after_kill_refetches_in_flight_page_without_duplicating(db, fast_retries):
    """Simulate `kill -9` mid-request: a job left 'in_progress' with its rows already present
    (worst case). The next run must recover it, re-fetch it, and replace, not append, its rows."""
    f = fake()
    run_crawl(f, DAY, DAY)
    with session_scope() as s:
        s.get(CrawlJob, P1).status = "in_progress"
        s.get(CrawlRun, 1).status = "running"            # the killed run never closed
    r2 = run_crawl(f, DAY, DAY)
    assert f.attempts(P1) == 2                            # fetched once per run
    assert f.attempts(P2) == 1                            # done page untouched
    # The re-fetch must SUCCEED (replace rows), not crash on the existing rows and stay pending.
    assert job(P1)["status"] == "done" and r2["status"] == "finished"
    assert outcomes(P1) == ["ok", "ok"]
    assert _row_count() == 10 and stored_positions() == list(range(1, 11))
    with session_scope() as s:
        assert s.get(CrawlRun, 1).status == "interrupted"  # the dead run is closed honestly


def test_retry_failed_reopens_only_failed_pages(db, fast_retries):
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    run_crawl(f, DAY, DAY)
    assert job(P2)["status"] == "failed"
    del f.forever[P2]                                     # the outage is over
    run_crawl(f, DAY, DAY, retry_failed=True)
    assert job(P2)["status"] == "done"
    assert f.attempts(P1) == 1                            # page 1 was never re-fetched
    assert _row_count() == 10
