"""Days, brands, keywords, stores, cities."""
from typing import Dict, List

from app.metrics_service.repos.base import fetch_all


def days() -> List[str]:
    return [r["day"] for r in fetch_all("SELECT DISTINCT day FROM serp_coverage ORDER BY day")]


def brands() -> List[str]:
    return [r["brand"] for r in fetch_all("SELECT DISTINCT brand FROM serp_results ORDER BY brand")]


def keywords() -> Dict[str, int]:
    return {r["keyword"]: r["monthly_searches"]
            for r in fetch_all("SELECT keyword, monthly_searches FROM keywords ORDER BY monthly_searches DESC")}


def stores(include_duplicates: bool = False) -> List[dict]:
    where = "" if include_duplicates else "WHERE canonical_store_id IS NULL"
    return [dict(r) for r in fetch_all(
        "SELECT store_id, name, city, canonical_store_id FROM stores %s ORDER BY store_id" % where)]


def duplicate_stores() -> List[dict]:
    return [dict(r) for r in fetch_all("SELECT store_id, canonical_store_id AS counted_as FROM stores "
                                       "WHERE canonical_store_id IS NOT NULL ORDER BY store_id")]


def cities() -> List[str]:
    return [r["city"] for r in fetch_all(
        "SELECT DISTINCT city FROM stores WHERE canonical_store_id IS NULL ORDER BY city")]
