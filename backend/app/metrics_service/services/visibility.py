"""Trend, where-we-lost-ground breakdown, and competitor shares."""
from collections import defaultdict

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.share import Data, change_point, daily_series, delta, share, top_gainer

_GROUP_KEY = {"keyword": lambda s: s.keyword, "store": lambda s: s.store_id, "city": lambda s: s.city}


def _spanning(f: R.Filters, cur: D.Window, base: D.Window) -> Data:
    """Fetch once for the range covering both windows."""
    return Data(R.Filters(keyword=f.keyword, city=f.city, store_id=f.store_id,
                          start=min(cur.start, base.start), end=max(cur.end, base.end)))


def trend(brand: str, f: R.Filters) -> D.TrendOut:
    data = Data(f)
    return D.TrendOut(brand=brand, keyword=f.keyword, city=f.city, store_id=f.store_id,
                      points=[D.TrendPoint(day=d, share=s) for d, s in daily_series(data, data.searches, brand)])


def breakdown(brand: str, by: str, f: R.Filters, cur: D.Window, base: D.Window) -> D.BreakdownOut:
    data = _spanning(f, cur, base)
    key = _GROUP_KEY[by]
    names = {s["store_id"]: s["name"] for s in R.stores()}
    kw_w = R.keywords()
    groups = defaultdict(list)
    for s in data.searches:
        groups[key(s)].append(s)
    rows = []
    for g, ss in groups.items():
        cur_rows = [s for s in ss if cur.start <= s.day <= cur.end]
        base_rows = [s for s in ss if base.start <= s.day <= base.end]
        c, b = share(data, cur_rows, brand), share(data, base_rows, brand)
        dl = delta(c, b)
        cp = change_point([(d, sh.total) for d, sh in daily_series(data, [s for s in ss if s.day <= cur.end], brand)])
        rows.append(D.BreakdownRow(
            group=g, label=names.get(g) if by == "store" else None,
            monthly_searches=kw_w.get(g) if by == "keyword" else None,
            current=c, baseline=b, delta=dl, since=cp[0] if cp else None,
            top_gainer=top_gainer(data, cur_rows, base_rows, brand) if (dl.total or 0) < 0 else None))
    # biggest loss first; weight keyword losses by volume so 'protein bar' outranks 'matcha'
    rows.sort(key=lambda r: (r.delta.total if r.delta.total is not None else 1.0) * (r.monthly_searches or 1))
    return D.BreakdownOut(brand=brand, by=by, current=cur, baseline=base, rows=rows)


def competitors(f: R.Filters, cur: D.Window, base: D.Window) -> D.CompetitorsOut:
    data = _spanning(f, cur, base)
    cur_rows = [s for s in data.searches if cur.start <= s.day <= cur.end]
    base_rows = [s for s in data.searches if base.start <= s.day <= base.end]
    upto = [s for s in data.searches if s.day <= cur.end]
    out = []
    for b in R.brands():
        c, bs = share(data, cur_rows, b), share(data, base_rows, b)
        cp = change_point([(d, sh.total) for d, sh in daily_series(data, upto, b)])
        out.append(D.BrandRow(brand=b, current=c, baseline=bs, delta=delta(c, bs), since=cp[0] if cp else None))
    out.sort(key=lambda r: -(r.delta.total or 0))
    return D.CompetitorsOut(keyword=f.keyword, city=f.city, store_id=f.store_id, current=cur, baseline=base, brands=out)
