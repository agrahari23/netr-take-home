"""Crawler behaviour against a fake QuickShelf (no network, no real sleeps).

Fixture: one store (S1), one keyword (protein bar), one day, 10 results -> page 1 (8 rows) + page 2 (2 rows).
So a clean crawl makes exactly 2 search calls. A page gets 2 rounds of 4 non-429 attempts = 8 in total
(ATTEMPTS_PER_ROUND, MAX_ATTEMPTS), then it's 'failed' until someone asks with retry_failed.
"""
import httpx
import pytest
from sqlalchemy import func, select

from app.config.db import session_scope
from app.crawl_service.worker import ATTEMPTS_PER_ROUND, MAX_ATTEMPTS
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
    """5 x 429, then 3 x 500, then OK. Counted attempts = 3 (500s) + 1 (ok) = 4, all in the first round.
    If 429s counted, it would be 5 + 3 + 1 = 9."""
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
    """The '502 on pages 2-3' pattern: 2 rounds x 4 = 8 attempts, then mark failed; page 1 is kept."""
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    r = run_crawl(f, DAY, DAY)
    assert r["status"] == "finished"                      # finished = nothing left to try, not 'all succeeded'
    assert f.attempts(P2) == MAX_ATTEMPTS == 8
    assert job(P1)["status"] == "done" and job(P2)["status"] == "failed"
    assert (r["stats"]["done"], r["stats"]["failed"]) == (1, 1)   # one page failed, not one per round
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


# ----------------------------------------------------------------------------- second round

def test_a_page_that_fails_four_times_is_retried_at_the_end_of_the_same_run(db, fast_retries):
    """Seen for real: 4 soft failures in a row lost a whole search (24 rows), and restarting never got it back."""
    f = fake()
    f.script(P1, [FakeQuickShelf.soft_empty] * ATTEMPTS_PER_ROUND)
    r = run_crawl(f, DAY, DAY)
    # Round 1: 4 soft failures. Round 2: the 5th call works, and only then is page 2 known about.
    assert f.calls == [P1] * 5 + [P2]
    assert job(P1)["status"] == "done" and job(P1)["attempts"] == 5
    assert stored_positions() == list(range(1, 11))
    assert r["status"] == "finished"
    assert (r["stats"]["done"], r["stats"]["failed"]) == (2, 0)


def test_a_page_found_in_the_second_round_gets_its_own_second_round(db, fast_retries):
    f = fake()
    f.script(P1, [FakeQuickShelf.status(500)] * 4)
    f.script(P2, [FakeQuickShelf.status(500)] * 4)
    run_crawl(f, DAY, DAY)
    assert (f.attempts(P1), f.attempts(P2)) == (5, 5)
    assert stored_positions() == list(range(1, 11))


def _set_job(key, **values):
    with session_scope() as s:
        j = s.get(CrawlJob, key)
        for k, v in values.items():
            setattr(j, k, v)


@pytest.mark.parametrize("error", ["soft_empty: total missing/invalid", "http_5xx: http 502", "timeout", "bad_json"])
def test_restart_retries_a_temporary_failure_left_after_the_first_round(db, fast_retries, error):
    """Killed after round 1, before round 2 (also how a database from the older crawler looks)."""
    f = fake()
    run_crawl(f, DAY, DAY)
    _set_job(P2, status="failed", attempts=4, last_error=error)
    run_crawl(f, DAY, DAY)
    assert f.attempts(P2) == 2 and f.attempts(P1) == 1      # P2 fetched once more; the finished page isn't
    assert job(P2)["status"] == "done" and job(P2)["attempts"] == 5
    assert _row_count() == 10


def test_kill_during_the_second_round_keeps_the_limit(db, fast_retries):
    f = fake()
    run_crawl(f, DAY, DAY)
    _set_job(P2, status="in_progress", attempts=4)          # kill -9 in round 2
    f.always(P2, FakeQuickShelf.status(502))
    run_crawl(f, DAY, DAY)
    assert f.attempts(P2) == 1 + 4                          # 1 from the first crawl + round 2 only
    assert job(P2)["status"] == "failed" and job(P2)["attempts"] == 8


def test_restarts_do_not_retry_a_page_forever(db, fast_retries):
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    for _ in range(3):
        run_crawl(f, DAY, DAY)
    assert f.attempts(P2) == 8 and f.attempts(P1) == 1


@pytest.mark.parametrize("values", [
    {"status": "failed", "attempts": 1, "last_error": "http_4xx: http 400"},             # our request is wrong
    {"status": "rejected", "attempts": 4, "last_error": "echo_mismatch: store_id S9"},   # bad data, not a hiccup
])
def test_restart_does_not_retry_permanent_failures(db, fast_retries, values):
    f = fake()
    run_crawl(f, DAY, DAY)
    _set_job(P2, **values)
    run_crawl(f, DAY, DAY)
    assert f.attempts(P2) == 1 and job(P2)["status"] == values["status"]


def test_restart_only_retries_the_days_it_was_asked_for(db, fast_retries):
    f = fake()
    run_crawl(f, DAY, DAY)
    _set_job(P2, status="failed", attempts=4, last_error="http_5xx: http 500")
    f.serps[("S1", "protein bar", "2026-11-02")] = SERP
    run_crawl(f, "2026-11-02", "2026-11-02")
    assert f.attempts(P2) == 1 and job(P2)["status"] == "failed"


def test_second_round_starts_with_short_waits_again(db, monkeypatch):
    """Waits double with each attempt. Carrying on from attempt 5 would wait 8s each time: 110 always-failing pages
    x 3 waits x 8s / 6 workers = 440s added to every full crawl."""
    import app.crawl_service.worker as W
    waits = []
    monkeypatch.setattr(W, "backoff", lambda n: waits.append(n) or 0)
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    run_crawl(f, DAY, DAY)
    assert waits == [1, 2, 3, 1, 2, 3]                      # no wait after a round's last attempt


def test_retry_failed_reopens_only_failed_pages(db, fast_retries):
    f = fake()
    f.always(P2, FakeQuickShelf.status(502))
    run_crawl(f, DAY, DAY)
    assert job(P2)["status"] == "failed"
    del f.forever[P2]                                     # the outage is over
    run_crawl(f, DAY, DAY)
    assert job(P2)["status"] == "failed"                  # out of attempts, so a plain restart leaves it
    run_crawl(f, DAY, DAY, retry_failed=True)
    assert job(P2)["status"] == "done"
    assert f.attempts(P1) == 1                            # page 1 was never re-fetched
    assert _row_count() == 10
