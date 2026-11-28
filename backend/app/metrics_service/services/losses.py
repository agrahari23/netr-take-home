"""Where we lost ground, per keyword x city (where decisions get made: ad budgets, distributor calls).

For each keyword x city, find a sustained drop with change_point(). If there is one starting on day S:
  before = the up-to-7 days before S (clean: no post-drop days in it)
  since  = S .. latest day
The gainer is the competitor whose share rose most over the same two windows. Stock lists our
products in that keyword that are out of stock now at stores in that city.
Claims stay within what the data shows: shares and slots, not spend or intent.
"""
from collections import defaultdict
from typing import List, Optional

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import FINDING_MIN_DROP, latest_day, shift
from app.metrics_service.services.share import Data, change_point, daily_series, delta, share, top_gainer
from app.metrics_service.services.stock import outages

PRE_WINDOW_DAYS = 7


def pre_window(since: str, first_day: str) -> D.Window:
    """The up-to-7 days before `since`, clipped to the data."""
    return D.Window(start=max(first_day, shift(since, -PRE_WINDOW_DAYS)), end=shift(since, -1))


def losses(brand: str, min_drop: float = FINDING_MIN_DROP) -> D.LossesOut:
    last = latest_day()
    days = R.days()
    data = Data(R.Filters(end=last))
    names = {s["store_id"]: s["name"] for s in R.stores()}
    ongoing = [o for o in outages(brand).outages if o.ongoing]

    groups = defaultdict(list)
    for s in data.searches:
        groups[(s.keyword, s.city)].append(s)

    out: List[D.Loss] = []
    stable, no_results = 0, []
    for (kw, city), ss in sorted(groups.items()):
        measured = [s for s in ss if s.measured]
        if not measured:
            continue                                  # never measured: neither stable nor a loss
        if all(s.slots == 0 for s in measured):
            no_results.append(D.Pair(keyword=kw, city=city))   # platform returns nothing: no shelf to hold
            continue
        cp = change_point([(d, sh.total) for d, sh in daily_series(data, ss, brand)], direction=-1)
        if not cp:
            stable += 1
            continue
        since = cp[0]
        pw = pre_window(since, days[0])
        before_rows = [s for s in ss if pw.start <= s.day <= pw.end]
        since_rows = [s for s in ss if s.day >= since]
        b, a = share(data, before_rows, brand), share(data, since_rows, brand)
        dl = delta(a, b)
        if dl.total is None or dl.total > -min_drop:
            stable += 1
            continue
        out.append(D.Loss(
            keyword=kw, city=city, monthly_searches=ss[0].weight, since=since,
            before_window=pw, since_window=D.Window(start=since, end=last),
            before=b, since_share=a, delta=dl,
            gainer=_gainer(data, before_rows, since_rows, brand),
            stock=[D.StockHit(product_id=o.product_id, title=o.title, store_id=o.store_id, store_name=o.store_name,
                              out_since=o.start)
                   for o in ongoing if o.city == city and kw in o.keywords],
            stores=_stores(data, before_rows, since_rows, brand, names, ongoing, kw)))
    out.sort(key=lambda l: l.delta.total * l.monthly_searches)
    return D.LossesOut(brand=brand, latest_day=last, losses=out, stable_pairs=stable, no_results_pairs=no_results)


def _gainer(data: Data, before_rows, since_rows, brand: str) -> Optional[D.Gainer]:
    g = top_gainer(data, since_rows, before_rows, brand)
    if not g:
        return None
    b, a = share(data, before_rows, g), share(data, since_rows, g)
    return D.Gainer(brand=g, before=b, since=a, delta=delta(a, b))


def _stores(data: Data, before_rows, since_rows, brand, names, ongoing, kw) -> List[D.StoreLoss]:
    rows = []
    for st in sorted({s.store_id for s in before_rows + since_rows}):
        b = share(data, [s for s in before_rows if s.store_id == st], brand)
        a = share(data, [s for s in since_rows if s.store_id == st], brand)
        rows.append(D.StoreLoss(store_id=st, store_name=names.get(st), before=b, since=a, delta=delta(a, b),
                                out_of_stock=sorted({o.product_id for o in ongoing
                                                     if o.store_id == st and kw in o.keywords})))
    rows.sort(key=lambda r: r.delta.total if r.delta.total is not None else 1.0)
    return rows
