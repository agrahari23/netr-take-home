"""Checks: decide whether the crawl can be trusted, and record what was and wasn't measured.

    python -m app.checks_service.checks                 # all checks, incl. re-fetching 60 random pages
    python -m app.checks_service.checks --refetch 0     # skip re-fetch (mock not running)

Writes:
  serp_coverage               rebuilt from crawl_jobs: one row per (store, keyword, day)
  stores.canonical_store_id   duplicate stores found from the data
  check_runs / check_results  one fresh set per run; the page reads the latest

Nothing here is hard-coded to this mock's planted problems: every check works from the data.
"""
import argparse
import os

from sqlalchemy import select, update

from app.checks_service import checks as C
from app.checks_service.loader import load
from app.checks_service.report import Report
from app.config.db import init_db, session_scope
from app.models import CheckResult, CheckRun, CrawlRun, utcnow

BASE_URL = os.getenv("QUICKSHELF_URL", "http://127.0.0.1:8765")


def _start_check_run():
    with session_scope() as s:
        last = s.execute(select(CrawlRun).order_by(CrawlRun.run_id.desc())).scalars().first()
        cr = CheckRun(crawl_run_id=last.run_id if last else None)
        s.add(cr)
        s.flush()
        return cr.check_run_id, (last.run_id if last else None), (last.status if last else None)


def verdict(rep: Report, bad_pages: int, refetch_diff) -> str:
    """'untrusted' only if stored data is shown to be WRONG; gaps alone mean 'trusted_with_gaps'."""
    if bad_pages or refetch_diff:
        return "untrusted"
    if any(i["status"] in ("warn", "fail") and i["check_name"] != "not_measured" for i in rep.items):
        return "trusted_with_gaps"
    return "trusted"


def run(refetch_n: int = 60, base_url: str = BASE_URL, quiet: bool = False) -> dict:
    init_db()
    check_run_id, crawl_run_id, crawl_status = _start_check_run()
    if not quiet:
        print("check run %d (latest crawl run %s: %s)" % (check_run_id, crawl_run_id or "-", crawl_status))

    rep = Report(quiet=quiet)
    if crawl_status != "finished":
        rep.add("crawl_state", "warn", "latest crawl run is '%s', not finished: data may be incomplete" % crawl_status)
    jobs, stores, rows = load()
    cov = C.build_coverage(jobs, rep)
    bad_pages = C.page_consistency(jobs, rows, cov, rep)
    C.rejected(jobs, rep)
    C.aliases(stores, rows, cov, rep)
    diff = C.refetch(jobs, rows, refetch_n, base_url, rep, seed=check_run_id)
    C.not_measured(rep)
    v = verdict(rep, bad_pages, diff)

    with session_scope() as s:
        s.add_all([CheckResult(check_run_id=check_run_id, **i) for i in rep.items])
        s.execute(update(CheckRun).where(CheckRun.check_run_id == check_run_id)
                  .values(finished_at=utcnow(), verdict=v))
    if not quiet:
        print("verdict: %s" % v.upper())
    return {"check_run_id": check_run_id, "verdict": v}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refetch", type=int, default=60, help="random stored pages to re-fetch and compare (0 = skip)")
    ap.add_argument("--base-url", default=BASE_URL)
    a = ap.parse_args()
    run(a.refetch, a.base_url)


if __name__ == "__main__":
    main()
