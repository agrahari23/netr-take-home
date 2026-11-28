"""First-screen (positions 1-8) data: the input to every share metric."""
from typing import List, Optional

from app.metrics_service.repos.base import (CANONICAL_STORE_JOIN, FIRST_SCREEN, BrandSlots, Filters, SearchRow,
                                            fetch_all)


def searches(f: Filters) -> List[SearchRow]:
    """Every search in scope, measured or not, so coverage can be reported."""
    where, p = f.where()
    rows = fetch_all("""
        SELECT c.store_id, s.city, c.keyword, k.monthly_searches AS weight, c.day, c.status,
               c.first_screen_ok AS measured,
               (SELECT COUNT(*) FROM serp_results r
                 WHERE r.store_id = c.store_id AND r.keyword = c.keyword AND r.day = c.day
                   AND r.position <= :fs) AS slots
        FROM serp_coverage c
        %s
        JOIN keywords k ON k.keyword = c.keyword
        WHERE 1=1 %s""" % (CANONICAL_STORE_JOIN, where), {**p, "fs": FIRST_SCREEN})
    return [SearchRow(r["store_id"], r["city"], r["keyword"], r["weight"], r["day"], r["status"],
                      bool(r["measured"]), r["slots"] if r["measured"] else 0) for r in rows]


def brand_slots(f: Filters, brand: Optional[str] = None) -> List[BrandSlots]:
    """Per search x brand: first-screen slot counts. Only measured searches, only canonical stores."""
    where, p = f.where()
    if brand:
        where += " AND r.brand = :brand"; p["brand"] = brand
    rows = fetch_all("""
        SELECT c.store_id, s.city, c.keyword, c.day, r.brand,
               SUM(r.sponsored = 0) AS organic, SUM(r.sponsored = 1) AS sponsored,
               SUM(r.in_stock = 1) AS in_stock
        FROM serp_coverage c
        %s
        JOIN serp_results r ON r.store_id = c.store_id AND r.keyword = c.keyword AND r.day = c.day
                           AND r.position <= :fs
        WHERE c.first_screen_ok = 1 %s
        GROUP BY c.store_id, c.keyword, c.day, r.brand""" % (CANONICAL_STORE_JOIN, where), {**p, "fs": FIRST_SCREEN})
    return [BrandSlots(r["store_id"], r["city"], r["keyword"], r["day"], r["brand"],
                       r["organic"], r["sponsored"], r["in_stock"]) for r in rows]
