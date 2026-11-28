"""Shared request validation, as FastAPI dependencies.

Validation is strict on purpose: a typo'd keyword or an out-of-range day must be an error,
not a silent empty result that looks like 'zero visibility'.
"""
from typing import Optional

from fastapi import Depends, HTTPException, Query

from app.metrics_service import repos as R
from app.metrics_service import services as S

DAY = r"^\d{4}-\d{2}-\d{2}$"


def bad(msg: str):
    raise HTTPException(status_code=422, detail=msg)


class Ref:
    """Reference values from the data, loaded once per request, with validators."""

    def __init__(self):
        self.days = R.days()
        self.keywords = R.keywords()
        self.brands = R.brands()
        self.cities = R.cities()
        self.stores = {s["store_id"] for s in R.stores()}
        self.dupes = {d["store_id"]: d["counted_as"] for d in R.duplicate_stores()}
        if not self.days:
            raise HTTPException(status_code=503, detail="no crawled data yet: run the crawler and checks first")

    def day(self, d: Optional[str], name: str = "day") -> Optional[str]:
        if d is not None and d not in self.days:
            bad("%s=%s is outside the data (%s to %s)" % (name, d, self.days[0], self.days[-1]))
        return d

    def keyword(self, k: Optional[str]) -> Optional[str]:
        if k is not None and k not in self.keywords:
            bad("unknown keyword '%s'; tracked: %s" % (k, ", ".join(self.keywords)))
        return k

    def city(self, c: Optional[str]) -> Optional[str]:
        if c is not None and c not in self.cities:
            bad("unknown city '%s'; known: %s" % (c, ", ".join(self.cities)))
        return c

    def store(self, s: Optional[str]) -> Optional[str]:
        if s is None:
            return None
        if s in self.dupes:
            bad("store %s is a duplicate of %s (identical results); use %s" % (s, self.dupes[s], self.dupes[s]))
        if s not in self.stores:
            bad("unknown store '%s'" % s)
        return s

    def brand(self, b: str) -> str:
        if b not in self.brands:
            bad("unknown brand '%s'; seen: %s" % (b, ", ".join(self.brands)))
        return b

    def window(self, start: Optional[str], end: Optional[str]):
        self.day(start, "start")
        self.day(end, "end")
        if start and end and start > end:
            bad("start %s is after end %s" % (start, end))


def scope(keyword: Optional[str] = Query(None, description="e.g. 'protein bar'"),
          city: Optional[str] = Query(None),
          store_id: Optional[str] = Query(None, description="canonical store id, e.g. S01"),
          ref: Ref = Depends(Ref)):
    """keyword / city / store filters, validated. Returns (ref, Filters)."""
    return ref, R.Filters(keyword=ref.keyword(keyword), city=ref.city(city), store_id=ref.store(store_id))


def window_params(current_start: Optional[str] = Query(None, pattern=DAY),
                  current_end: Optional[str] = Query(None, pattern=DAY, description="default: latest day"),
                  baseline_start: Optional[str] = Query(None, pattern=DAY),
                  baseline_end: Optional[str] = Query(None, pattern=DAY),
                  current_days: int = Query(7, ge=1, le=31, description="used when current_start isn't given")):
    return current_start, current_end, baseline_start, baseline_end, current_days


def resolve_windows(ref: Ref, current_start, current_end, baseline_start, baseline_end, current_days):
    """Validated (current, baseline) windows; defaults to last 7 days vs the 7 before."""
    ref.window(current_start, current_end)
    ref.window(baseline_start, baseline_end)
    cur, base = S.default_windows(cur_end=current_end, cur_days=current_days, cur_start=current_start,
                                  base_start=baseline_start, base_end=baseline_end)
    if base.end >= cur.start:
        bad("baseline (%s..%s) must end before current (%s..%s) starts" % (base.start, base.end, cur.start, cur.end))
    if base.end < ref.days[0]:
        bad("baseline %s..%s has no data (data starts %s); pass baseline_start/baseline_end"
            % (base.start, base.end, ref.days[0]))
    return cur, base
