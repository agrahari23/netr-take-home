"""A throwaway in-memory copy of the TRUSTED rows: the only thing generated SQL can ever see.

The metric repos apply the trust rules (no duplicate stores, only measured searches) in their own SQL.
A model writing its own SQL would forget them, so the rules are applied here, before it runs, and the
real database is detached. Raw responses, crawl jobs and duplicate stores aren't hidden: they aren't there.
"""
import sqlite3

from app.config.db import DB_PATH
from app.config.thresholds import FIRST_SCREEN

_CANONICAL = "JOIN src.stores s ON s.store_id = c.store_id AND s.canonical_store_id IS NULL"

_TABLES = {
    "shelf": """
        SELECT r.day, r.store_id, s.name AS store_name, s.city, r.keyword, r.position,
               r.position <= %d AS first_screen, r.product_id, r.title, r.brand, r.price, r.mrp,
               r.in_stock, r.sponsored
        FROM src.serp_coverage c %s
        JOIN src.serp_results r ON r.store_id = c.store_id AND r.keyword = c.keyword AND r.day = c.day
        WHERE c.first_screen_ok = 1""" % (FIRST_SCREEN, _CANONICAL),
    "searches": """
        SELECT c.day, c.store_id, s.name AS store_name, s.city, c.keyword, c.status, c.total AS total_results,
               c.first_screen_ok AS measured
        FROM src.serp_coverage c %s""" % _CANONICAL,
    "stores": "SELECT store_id, name, city FROM src.stores WHERE canonical_store_id IS NULL",
    "keywords": "SELECT keyword, monthly_searches FROM src.keywords",
}

SCHEMA = """\
shelf(day, store_id, store_name, city, keyword, position, first_screen, product_id, title, brand, price, mrp,
      in_stock, sponsored)   -- one row per listing seen; first_screen / in_stock / sponsored are 0 or 1
searches(day, store_id, store_name, city, keyword, status, total_results, measured)
      -- one row per search; status: complete | partial (first screen only) | empty (no results) | failed | pending
stores(store_id, name, city)
keywords(keyword, monthly_searches)
-- day is text 'YYYY-MM-DD'. price and mrp are rupees. Duplicate stores and unmeasured searches are already removed
-- from shelf."""


def open_snapshot() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", uri=True)
    try:
        conn.execute("ATTACH DATABASE ? AS src", (DB_PATH.resolve().as_uri() + "?mode=ro",))
        conn.execute("BEGIN")   # every table comes from the same moment, even mid-crawl
        for name, select in _TABLES.items():
            conn.execute("CREATE TABLE %s AS %s" % (name, select))
        conn.commit()
        conn.execute("DETACH DATABASE src")
    except Exception:
        conn.close()
        raise
    return conn
