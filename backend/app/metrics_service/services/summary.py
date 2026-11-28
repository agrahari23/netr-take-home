"""The morning summary: yesterday's number, and the few findings that explain it."""
from collections import defaultdict
from typing import List

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import (FINDING_MIN_DROP, HIGH_VOLUME_KEYWORD, latest_day, nice_day, pct,
                                                 pts, shift)
from app.metrics_service.services.reference import quality
from app.metrics_service.services.share import Data, change_point, daily_series, delta, share, top_gainer
from app.metrics_service.services.stock import outages


def _loss_findings(data: Data, brand: str) -> List[D.Finding]:
    """Sustained drops per keyword x city: when it started, how big, and who gained."""
    groups = defaultdict(list)
    for s in data.searches:
        groups[(s.keyword, s.city)].append(s)
    losses = []
    for (kw, city), ss in groups.items():
        cp = change_point([(d, sh.total) for d, sh in daily_series(data, ss, brand)], direction=-1)
        if not cp or cp[2] - cp[1] > -FINDING_MIN_DROP:
            continue
        since = cp[0]
        before = [s for s in ss if s.day < since]
        after = [s for s in ss if s.day >= since]
        sb, sa = share(data, before, brand), share(data, after, brand)
        own = delta(sa, sb)
        gainer = top_gainer(data, after, before, brand)
        g_txt = ""
        if gainer:
            gd = delta(share(data, after, gainer), share(data, before, gainer))
            g_txt = " %s gained %s (organic %s, sponsored %s)." % (gainer, pts(gd.total), pts(gd.organic), pts(gd.sponsored))
        impact = (sa.total - sb.total) * ss[0].weight   # volume-weighted, so big keywords rank first
        losses.append((impact, D.Finding(
            kind="loss", severity="high" if ss[0].weight >= HIGH_VOLUME_KEYWORD else "medium",
            text="'%s' in %s: first-screen share (top 8) %s -> %s since %s (organic %s, sponsored %s).%s"
                 % (kw, city, pct(sb.total), pct(sa.total), nice_day(since), pts(own.organic), pts(own.sponsored), g_txt))))
    return [f for _, f in sorted(losses, key=lambda x: x[0])]


def _stock_findings(brand: str) -> List[D.Finding]:
    """Ongoing outages, one finding per product."""
    by_prod = defaultdict(list)
    for o in outages(brand).outages:
        if o.ongoing:
            by_prod[(o.product_id, o.title)].append(o)
    out = []
    for (pid, title), os_ in by_prod.items():
        hits = sum(o.first_screen_hits for o in os_)
        out.append(D.Finding(
            kind="stock", severity="high" if hits else "medium",
            text="%s (%s) out of stock at %s since %s. It still showed on the first screen %d times while unsellable."
                 % (title, pid, ", ".join("%s (%s)" % (o.store_name, o.store_id) for o in os_),
                    nice_day(min(o.start for o in os_)), hits)))
    return out


def _data_findings(q: D.QualityOut, y: D.Share, day: str) -> List[D.Finding]:
    out = []
    gaps = [c for c in q.checks if c.check_name == "coverage" and c.status in ("warn", "fail") and c.scope]
    if q.verdict == "untrusted":
        out.append(D.Finding(kind="data", severity="high", text="Data checks FAILED: numbers may be wrong. See data quality."))
    partial = [c for c in gaps if c.status == "warn"]
    missing = [c for c in gaps if c.status == "fail"]
    if missing:
        out.append(D.Finding(kind="data", severity="medium",
                             text="%d store-day(s) have searches NOT measured, e.g. %s. Shown as 'no data', never as zero."
                                  % (len(missing), missing[0].scope)))
    if partial:
        out.append(D.Finding(kind="data", severity="info",
                             text="%d store-day(s) only partly measured (first screen complete, deeper ranks missing), e.g. %s."
                                  % (len(partial), partial[0].scope)))
    if not y.coverage.searches_measured:
        out.append(D.Finding(kind="data", severity="high", text="Nothing measured for %s." % day))
    return out


def summary(brand: str) -> D.SummaryOut:
    day = latest_day()
    base = D.Window(start=shift(day, -7), end=shift(day, -1))
    data = Data(R.Filters(end=day))
    y = share(data, data.subset(lambda s: s.day == day), brand)
    b = share(data, data.subset(lambda s: base.start <= s.day <= base.end), brand)
    q = quality()
    findings = _loss_findings(data, brand) + _stock_findings(brand) + _data_findings(q, y, day)

    dl = delta(y, b)
    head = "%s held %s of first-screen slots (top 8) on %s (%s vs the prior 7 days)." % (brand, pct(y.total), nice_day(day), pts(dl.total))
    top = next((f for f in findings if f.kind in ("loss", "stock")), None)
    if top:
        head += " Biggest issue: " + top.text
    return D.SummaryOut(brand=brand, day=day, headline=head, yesterday=y, baseline=b, baseline_window=base,
                        delta=dl, findings=findings, data_verdict=q.verdict)
