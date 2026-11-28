"""Shared query plumbing: filters, row types, and the one function that runs SQL.

Trust rules are applied in the repo layer, once, so no caller can forget them:
  * duplicate stores (stores.canonical_store_id IS NOT NULL) are never returned
  * first-screen rows come only from searches whose page 1 was measured (serp_coverage.first_screen_ok)
"""
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import text

from app.config.db import session_scope
from app.config.thresholds import FIRST_SCREEN

CANONICAL_STORE_JOIN = "JOIN stores s ON s.store_id = c.store_id AND s.canonical_store_id IS NULL"


@dataclass(frozen=True)
class Filters:
    keyword: Optional[str] = None
    city: Optional[str] = None
    store_id: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None

    def where(self, alias_cov: str = "c", alias_store: str = "s"):
        """SQL fragment (starting with ' AND ...') and its bound params."""
        sql, p = [], {}
        if self.keyword:
            sql.append("%s.keyword = :keyword" % alias_cov); p["keyword"] = self.keyword
        if self.city:
            sql.append("%s.city = :city" % alias_store); p["city"] = self.city
        if self.store_id:
            sql.append("%s.store_id = :store_id" % alias_cov); p["store_id"] = self.store_id
        if self.start:
            sql.append("%s.day >= :start" % alias_cov); p["start"] = self.start
        if self.end:
            sql.append("%s.day <= :end" % alias_cov); p["end"] = self.end
        return (" AND " + " AND ".join(sql)) if sql else "", p


@dataclass(frozen=True)
class SearchRow:
    """One store x keyword x day search, whether or not it was measured."""
    store_id: str
    city: str
    keyword: str
    weight: int
    day: str
    status: str
    measured: bool          # first screen collected
    slots: int              # first-screen slots that exist (0 for a genuinely empty search)


@dataclass(frozen=True)
class BrandSlots:
    store_id: str
    city: str
    keyword: str
    day: str
    brand: str
    organic: int
    sponsored: int
    in_stock: int


def fetch_all(sql: str, params: Optional[dict] = None):
    with session_scope() as s:
        return s.execute(text(sql), params or {}).mappings().all()
