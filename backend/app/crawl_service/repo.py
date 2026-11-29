"""All crawler DB writes. Each function is one transaction."""
from typing import Iterable, List, Optional, Tuple

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.sqlite import insert

from app.config.db import session_scope
from app.crawl_service.validate import TEMPORARY_OUTCOMES, Verdict, pages_needed
from app.models import CrawlJob, CrawlRun, Keyword, RawResponse, SerpResult, Store, utcnow

JobKey = Tuple[str, str, str, int]  # store, keyword, day, page


def _job_where(k: JobKey):
    s, kw, d, p = k
    return (CrawlJob.store_id == s, CrawlJob.keyword == kw, CrawlJob.day == d, CrawlJob.page == p)


def start_run() -> int:
    with session_scope() as s:
        # A previous run that never closed was killed.
        s.execute(update(CrawlRun).where(CrawlRun.status == "running")
                  .values(status="interrupted", finished_at=utcnow()))
        run = CrawlRun()
        s.add(run)
        s.flush()
        return run.run_id


def finish_run(run_id: int, status: str, requests: int):
    with session_scope() as s:
        counts = dict(s.execute(select(CrawlJob.status, func.count()).where(CrawlJob.run_id == run_id)
                                .group_by(CrawlJob.status)).all())
        s.execute(update(CrawlRun).where(CrawlRun.run_id == run_id).values(
            status=status, finished_at=utcnow(), requests_made=requests,
            jobs_done=counts.get("done", 0), jobs_failed=counts.get("failed", 0) + counts.get("rejected", 0)))


def upsert_reference(stores: List[dict], keywords: List[dict]):
    with session_scope() as s:
        for st in stores:
            vals = {k: st.get(k) for k in ("store_id", "name", "city", "lat", "lng")}
            # Never touch canonical_store_id here: that belongs to the alias check.
            s.execute(insert(Store).values(**vals, updated_at=utcnow()).on_conflict_do_update(
                index_elements=["store_id"], set_={**{k: v for k, v in vals.items() if k != "store_id"}, "updated_at": utcnow()}))
        for kw in keywords:
            s.execute(insert(Keyword).values(keyword=kw["keyword"], monthly_searches=kw["monthly_searches"],
                                             updated_at=utcnow()).on_conflict_do_update(
                index_elements=["keyword"], set_={"monthly_searches": kw["monthly_searches"], "updated_at": utcnow()}))


def recover_and_seed(stores: Iterable[str], keywords: Iterable[str], days: Iterable[str],
                     retry_failed: bool = False) -> int:
    """Make the queue ready: un-stick crashed jobs, optionally re-open failures, add new page-1 jobs.
    Returns how many in_progress jobs were recovered."""
    with session_scope() as s:
        recovered = s.execute(update(CrawlJob).where(CrawlJob.status == "in_progress")
                              .values(status="pending")).rowcount
        if retry_failed:
            s.execute(update(CrawlJob).where(CrawlJob.status.in_(("failed", "rejected")))
                      .values(status="pending", attempts=0))
        rows = [{"store_id": st, "keyword": kw, "day": d, "page": 1, "status": "pending",
                 "attempts": 0, "updated_at": utcnow()}
                for st in stores for kw in keywords for d in days]
        for i in range(0, len(rows), 500):
            s.execute(insert(CrawlJob).values(rows[i:i + 500]).on_conflict_do_nothing())
        return recovered


def reopen_temporary_failures(days: Iterable[str], max_attempts: int) -> int:
    """Put pages that failed for a temporary reason, and still have attempts left, back in the queue.
    `attempts` is kept, so the total stays capped across restarts. Returns how many were re-opened."""
    temporary = or_(*[or_(CrawlJob.last_error == o, CrawlJob.last_error.startswith(o + ":"))
                      for o in sorted(TEMPORARY_OUTCOMES)])
    with session_scope() as s:
        return s.execute(update(CrawlJob).where(
            CrawlJob.status == "failed", CrawlJob.attempts < max_attempts, CrawlJob.day.in_(list(days)), temporary)
            .values(status="pending").execution_options(synchronize_session=False)).rowcount


def pending_jobs() -> List[Tuple[JobKey, int]]:
    """(key, attempts) for every pending job. Newest day first so the morning view fills up first;
    store varies fastest so one slow store's jobs are spread across workers."""
    with session_scope() as s:
        q = (select(CrawlJob.store_id, CrawlJob.keyword, CrawlJob.day, CrawlJob.page, CrawlJob.attempts)
             .where(CrawlJob.status == "pending")
             .order_by(CrawlJob.day.desc(), CrawlJob.page, CrawlJob.keyword, CrawlJob.store_id))
        return [((r[0], r[1], r[2], r[3]), r[4]) for r in s.execute(q).all()]


def counts() -> dict:
    with session_scope() as s:
        return dict(s.execute(select(CrawlJob.status, func.count()).group_by(CrawlJob.status)).all())


def claim(k: JobKey, run_id: int):
    with session_scope() as s:
        s.execute(update(CrawlJob).where(*_job_where(k)).values(status="in_progress", run_id=run_id, updated_at=utcnow()))


def log_attempt(k: JobKey, run_id: int, attempt: int, http_status: Optional[int], outcome: str,
                elapsed_ms: int, body: Optional[str], session=None) -> int:
    """Store one attempt in raw_responses. Pass a session to join a bigger transaction."""
    raw = RawResponse(run_id=run_id, store_id=k[0], keyword=k[1], day=k[2], page=k[3], attempt=attempt,
                      http_status=http_status, outcome=outcome, elapsed_ms=elapsed_ms, body=body)
    if session is not None:
        session.add(raw)
        session.flush()
        return raw.raw_id
    with session_scope() as s:
        s.add(raw)
        s.flush()
        return raw.raw_id


def save_success(k: JobKey, run_id: int, attempt: int, http_status: int, elapsed_ms: int, body: str,
                 v: Verdict) -> List[JobKey]:
    """Raw response + replace this page's rows + mark done + enqueue later pages, all atomic.
    If the process dies anywhere in here, nothing is written and the job is simply redone.
    Returns newly created follow-up page jobs."""
    store, kw, day, page = k
    new_jobs: List[JobKey] = []
    with session_scope() as s:
        raw_id = log_attempt(k, run_id, attempt, http_status, v.outcome, elapsed_ms, body, session=s)
        s.execute(delete(SerpResult).where(SerpResult.store_id == store, SerpResult.keyword == kw,
                                           SerpResult.day == day, SerpResult.page == page))
        if v.rows:
            s.execute(insert(SerpResult), [{
                "store_id": store, "keyword": kw, "day": day, "page": page,
                "position": r["position"], "product_id": r["product_id"], "title": r.get("title"),
                "brand": r["brand"], "price": r.get("price"), "mrp": r.get("mrp"),
                "in_stock": r["in_stock"], "sponsored": r["sponsored"], "raw_id": raw_id} for r in v.rows])
        s.execute(update(CrawlJob).where(*_job_where(k)).values(
            status="done", attempts=attempt, last_http=http_status, last_error=None,
            total_reported=v.total, run_id=run_id, updated_at=utcnow()))
        if page == 1:
            for p in range(2, pages_needed(v.total) + 1):
                res = s.execute(insert(CrawlJob).values(
                    store_id=store, keyword=kw, day=day, page=p, status="pending", attempts=0,
                    run_id=run_id, updated_at=utcnow()).on_conflict_do_nothing())
                if res.rowcount:
                    new_jobs.append((store, kw, day, p))
    return new_jobs


def save_failure(k: JobKey, run_id: int, attempts: int, last_http: Optional[int], last_error: str,
                 status: str, total: Optional[int] = None):
    """status: 'pending' (will retry later in this run), 'failed' or 'rejected' (gave up)."""
    with session_scope() as s:
        s.execute(update(CrawlJob).where(*_job_where(k)).values(
            status=status, attempts=attempts, last_http=last_http, last_error=last_error,
            total_reported=total, run_id=run_id, updated_at=utcnow()))
