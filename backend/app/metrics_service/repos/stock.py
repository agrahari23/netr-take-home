"""Stock sightings per product x store x day."""
from typing import List

from app.metrics_service.repos.base import FIRST_SCREEN, fetch_all


def product_stock(brand: str) -> List[dict]:
    """How often each product was seen, how often out of stock, and first-screen hits."""
    return [dict(r) for r in fetch_all("""
        SELECT r.product_id, MAX(r.title) AS title, r.store_id, s.name AS store_name, s.city, r.day,
               COUNT(*) AS seen, SUM(r.in_stock = 0) AS oos,
               SUM(r.position <= :fs) AS first_screen_hits,
               GROUP_CONCAT(DISTINCT r.keyword) AS keywords
        FROM serp_results r
        JOIN stores s ON s.store_id = r.store_id AND s.canonical_store_id IS NULL
        WHERE r.brand = :brand
        GROUP BY r.product_id, r.store_id, r.day
        ORDER BY r.product_id, r.store_id, r.day""", {"brand": brand, "fs": FIRST_SCREEN})]
