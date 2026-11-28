"""Sustained stock outages.

Rule (thresholds in app/config/thresholds.py; evidence in scripts/outage_sim.py):
  * unit: one product at one store (stock is per dark store; no minimum number of stores)
  * a day is OUT only if EVERY sighting of the product at that store that day said out of stock
    (in this data, two searches on the same day can disagree)
  * a day the product wasn't seen at all breaks the streak: not seen = not measured, not "out"
  * outage = >= min_days consecutive OUT days AND >= min_sightings OUT sightings across them
"""
from collections import defaultdict
from typing import Dict, List, NamedTuple, Tuple

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS, latest_day, shift


class Run(NamedTuple):
    start: str
    end: str
    days: int
    sightings: int


def detect_runs(daily: Dict[str, Tuple[int, int]], min_days: int = OUTAGE_MIN_DAYS,
                min_sightings: int = OUTAGE_MIN_SIGHTINGS) -> List[Run]:
    """Pure rule. daily = {day: (seen, out_of_stock)} for ONE product at ONE store.
    Returns the outage runs that satisfy the rule."""
    out_days = sorted(d for d, (seen, oos) in daily.items() if seen > 0 and oos == seen)
    runs, streak = [], []
    for d in out_days + [None]:
        if d is not None and streak and d == shift(streak[-1], 1):
            streak.append(d)
            continue
        if streak:
            sightings = sum(daily[x][0] for x in streak)
            if len(streak) >= min_days and sightings >= min_sightings:
                runs.append(Run(streak[0], streak[-1], len(streak), sightings))
        streak = [d] if d is not None else []
    return runs


def outages(brand: str, min_days: int = OUTAGE_MIN_DAYS, min_sightings: int = OUTAGE_MIN_SIGHTINGS) -> D.OutagesOut:
    last = latest_day()
    daily = defaultdict(dict)                       # (product, store) -> {day: (seen, oos)}
    info, hits, kws = {}, {}, {}
    for r in R.product_stock(brand):
        k = (r["product_id"], r["store_id"])
        info[k] = r
        daily[k][r["day"]] = (r["seen"], r["oos"])
        hits[(k, r["day"])] = r["first_screen_hits"]
        kws[(k, r["day"])] = set((r["keywords"] or "").split(",")) - {""}
    out = []
    for k, series in daily.items():
        for run in detect_runs(series, min_days, min_sightings):
            span = [d for d in sorted(series) if run.start <= d <= run.end]
            i = info[k]
            out.append(D.Outage(
                product_id=k[0], title=i["title"], store_id=k[1], store_name=i["store_name"], city=i["city"],
                start=run.start, end=run.end, days=run.days, sightings=run.sightings, ongoing=run.end == last,
                first_screen_hits=sum(hits[(k, d)] for d in span),
                keywords=sorted(set().union(*(kws[(k, d)] for d in span)))))
    out.sort(key=lambda o: (not o.ongoing, -o.days, -o.first_screen_hits, o.product_id, o.store_id))
    return D.OutagesOut(brand=brand, min_days=min_days, min_sightings=min_sightings, latest_day=last, outages=out)
