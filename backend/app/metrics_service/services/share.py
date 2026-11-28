"""THE metric: first-screen share of search, and the math built on it.

  For one search (store x keyword x day):  brand slots in positions 1-8 / slots that exist in 1-8
  Across searches:  average weighted by the keyword's monthly searches (big searches matter more),
                    each canonical store weighted equally, each day weighted equally.
  Split:  organic + sponsored = total (owned vs rented visibility, never blended).
  in_stock:  slots where the brand's product was also in stock (visibility that can actually sell).
  Unmeasured searches are left out of the average and reported in `coverage`; if nothing in
  scope was measured, the value is None, never 0.
"""
from collections import defaultdict
from statistics import mean, pstdev
from typing import Dict, Iterable, List, Optional, Tuple

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import CHANGE_MIN_ABS, CHANGE_MIN_SIGMA, SearchKey


class Data:
    """Everything needed to compute shares for any brand in one scope, fetched once."""

    def __init__(self, f: R.Filters):
        self.searches = R.searches(f)
        self.slots: Dict[SearchKey, Dict[str, R.BrandSlots]] = defaultdict(dict)
        for b in R.brand_slots(f):
            self.slots[(b.store_id, b.keyword, b.day)][b.brand] = b

    def subset(self, pred) -> List[R.SearchRow]:
        return [s for s in self.searches if pred(s)]


def share(data: Data, searches: Iterable[R.SearchRow], brand: str) -> D.Share:
    searches = list(searches)
    all_w = sum(s.weight for s in searches)
    measured = [s for s in searches if s.measured]
    cov = D.Coverage(searches_expected=len(searches), searches_measured=len(measured),
                     searches_partial=sum(1 for s in measured if s.status == "partial"),
                     searches_empty=sum(1 for s in measured if s.slots == 0),
                     weight_measured_pct=(sum(s.weight for s in measured) / all_w) if all_w else None)
    usable = [s for s in measured if s.slots > 0]   # a genuinely empty search has no slots to win
    if not usable:
        return D.Share(state="no_results" if measured else "not_measured", coverage=cov)
    W = float(sum(s.weight for s in usable))
    acc = {"organic": 0.0, "sponsored": 0.0, "in_stock": 0.0}
    for s in usable:
        b = data.slots.get((s.store_id, s.keyword, s.day), {}).get(brand)
        if b:
            acc["organic"] += s.weight * b.organic / s.slots
            acc["sponsored"] += s.weight * b.sponsored / s.slots
            acc["in_stock"] += s.weight * b.in_stock / s.slots
    org, spon = acc["organic"] / W, acc["sponsored"] / W
    return D.Share(state="ok", total=round(org + spon, 4), organic=round(org, 4), sponsored=round(spon, 4),
                   in_stock=round(acc["in_stock"] / W, 4), coverage=cov)


def delta(cur: D.Share, base: D.Share) -> D.Delta:
    d = lambda a, b: None if a is None or b is None else round(a - b, 4)
    return D.Delta(total=d(cur.total, base.total), organic=d(cur.organic, base.organic),
                   sponsored=d(cur.sponsored, base.sponsored))


def daily_series(data: Data, searches: List[R.SearchRow], brand: str) -> List[Tuple[str, D.Share]]:
    by_day = defaultdict(list)
    for s in searches:
        by_day[s.day].append(s)
    return [(d, share(data, rows, brand)) for d, rows in sorted(by_day.items())]


def change_point(series: List[Tuple[str, Optional[float]]], direction: int = 0,
                 min_before: int = 3, min_after: int = 2) -> Optional[Tuple[str, float, float]]:
    """Single change-point that persists to the end of the series.
    Returns (first changed day, mean before, mean after) or None. direction: -1 drop, +1 rise, 0 either.
    Unmeasured days (None) are skipped, not treated as 0."""
    pts = [(d, v) for d, v in series if v is not None]
    best = None
    for i in range(min_before, len(pts) - min_after + 1):
        before, after = [v for _, v in pts[:i]], [v for _, v in pts[i:]]
        diff = mean(after) - mean(before)
        if direction and diff * direction <= 0:
            continue
        noise = max(pstdev(before), 0.01)
        if abs(diff) >= CHANGE_MIN_ABS and abs(diff) >= CHANGE_MIN_SIGMA * noise:
            if best is None or abs(diff) > abs(best[2] - best[1]):
                best = (pts[i][0], mean(before), mean(after))
    return best


def top_gainer(data: Data, cur_rows, base_rows, brand: str) -> Optional[str]:
    """The competitor whose first-screen share rose the most between base_rows and cur_rows."""
    best, best_d = None, 0.0
    for b in R.brands():
        if b == brand:
            continue
        d = delta(share(data, cur_rows, b), share(data, base_rows, b)).total
        if d is not None and d > best_d:
            best, best_d = b, d
    return best
