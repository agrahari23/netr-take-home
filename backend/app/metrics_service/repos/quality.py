"""Check results, coverage, and the raw ranked list for drill-down."""
from typing import List, Optional

from app.metrics_service.repos.base import CANONICAL_STORE_JOIN, fetch_all


def latest_check_run() -> Optional[dict]:
    r = fetch_all("SELECT check_run_id, finished_at, verdict FROM check_runs "
                  "WHERE finished_at IS NOT NULL ORDER BY check_run_id DESC LIMIT 1")
    return dict(r[0]) if r else None


def check_results(check_run_id: int) -> List[dict]:
    return [dict(r) for r in fetch_all("SELECT check_name, status, scope, detail FROM check_results "
                                       "WHERE check_run_id = :id ORDER BY id", {"id": check_run_id})]


def coverage_by_day() -> List[dict]:
    return [dict(r) for r in fetch_all("""
        SELECT c.day, SUM(c.status='complete') complete, SUM(c.status='partial') partial,
               SUM(c.status='empty') empty, SUM(c.status='failed') failed, SUM(c.status='pending') pending
        FROM serp_coverage c %s
        GROUP BY c.day ORDER BY c.day""" % CANONICAL_STORE_JOIN)]


def coverage_gaps_by_day() -> List[dict]:
    """Per day, over canonical stores: how many stores had partial / unmeasured searches, and how many searches."""
    return [dict(r) for r in fetch_all("""
        SELECT c.day,
               COUNT(DISTINCT CASE WHEN c.status = 'partial' THEN c.store_id END)            AS stores_partial,
               COUNT(DISTINCT CASE WHEN c.status IN ('failed','pending') THEN c.store_id END) AS stores_missing,
               SUM(c.status IN ('failed','pending'))                                         AS searches_missing
        FROM serp_coverage c %s
        GROUP BY c.day ORDER BY c.day""" % CANONICAL_STORE_JOIN)]


def duplicate_store_names() -> List[dict]:
    return [dict(r) for r in fetch_all("""
        SELECT d.store_id, d.name, k.store_id AS kept_id, k.name AS kept_name
        FROM stores d JOIN stores k ON k.store_id = d.canonical_store_id ORDER BY d.store_id""")]


def serp(store_id: str, keyword: str, day: str) -> dict:
    p = {"s": store_id, "k": keyword, "d": day}
    cov = fetch_all("SELECT status, total FROM serp_coverage WHERE store_id=:s AND keyword=:k AND day=:d", p)
    rows = fetch_all("SELECT position, product_id, title, brand, price, mrp, in_stock, sponsored FROM serp_results "
                     "WHERE store_id=:s AND keyword=:k AND day=:d ORDER BY position", p)
    return {"status": cov[0]["status"] if cov else None, "total": cov[0]["total"] if cov else None,
            "results": [dict(r, in_stock=bool(r["in_stock"]), sponsored=bool(r["sponsored"])) for r in rows]}
