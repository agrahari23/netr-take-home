"""The morning summary: one message, the tiles' numbers, and the findings behind them.

Headline, in priority order:
  untrusted  data checks failed -> say so, show nothing as fact
  no_data    nothing measured on the latest day
  problem    biggest sustained drop (keyword x city), plus any outage of ours in it;
             else the biggest ongoing outage
  watch      no sustained change, but the tile moved >= CHANGE_MIN_ABS: report it, don't call it a trend
  stable     nothing to act on: "All stable." plus the number, so the page never goes blank

Tile baseline: if there is a sustained drop, the 7 days BEFORE it started (the prior 7 days would
already contain post-drop days and understate it); otherwise the prior 7 days.
Wording claims only what the data shows (shares of slots), never spend or intent.
"""
from collections import defaultdict
from typing import List, Optional

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import (CHANGE_MIN_ABS, HIGH_VOLUME_KEYWORD, apportion, days_between, latest_day,
                                                 nice_day, pct, pts, pts_int, shift, window_text)
from app.metrics_service.services.losses import losses, pre_window
from app.metrics_service.services.reference import quality
from app.metrics_service.services.share import Data, delta, share
from app.metrics_service.services.stock import outages


def _stores_text(items) -> str:
    """'Alpha (S1)' / 'Alpha (S1) and Beta (S2)' / 'Alpha (S1), Beta (S2) and Gamma (S3)'"""
    names = ["%s (%s)" % (n, i) for i, n in items]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _loss_text(l: D.Loss) -> str:
    s = "%s in %s fell from %s to %s of first-screen slots (top 8) since %s." % (
        l.keyword[0].upper() + l.keyword[1:], l.city, pct(l.before.total), pct(l.since_share.total), nice_day(l.since))
    if l.gainer:
        g = l.gainer.delta
        total, (spon, org) = apportion(g.total, [g.sponsored, g.organic])  # parts add up to the total
        s += " %s's share rose %s (sponsored %s, organic %s)." % (
            l.gainer.brand, pts_int(total, signed=False), pts_int(spon), pts_int(org))
    if l.stock:
        by_prod = defaultdict(list)
        for h in l.stock:
            by_prod[h.title or h.product_id].append((h.store_id, h.store_name))
        for title, stores in by_prod.items():
            s += " Your %s is out of stock at %s." % (title, _stores_text(sorted(stores)))
    return s


def _outage_findings(brand: str) -> List[D.Finding]:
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
                 % (title, pid, _stores_text(sorted((o.store_id, o.store_name) for o in os_)),
                    nice_day(min(o.start for o in os_)), hits)))
    return out


def _data_findings(q: D.QualityOut, y: D.Share, day: str) -> List[D.Finding]:
    sev = {"untrusted": "high", "missing": "medium", "partial": "info"}
    out = [D.Finding(kind="data", severity=sev[n.kind], text=n.text) for n in q.notes if n.kind in sev]
    if not y.coverage.searches_measured:
        out.append(D.Finding(kind="data", severity="high", text="Nothing measured for %s." % nice_day(day)))
    return out


def summary(brand: str) -> D.SummaryOut:
    day = latest_day()
    days = R.days()
    data = Data(R.Filters(end=day))
    lo = losses(brand)
    q = quality()

    # Tile baseline: before the top drop if there is one, else the prior 7 days.
    top: Optional[D.Loss] = lo.losses[0] if lo.losses else None
    if top:
        base = pre_window(top.since, days[0])
        label = "%s, before the %s drop" % (window_text(base.start, base.end), nice_day(top.since))
    else:
        base = D.Window(start=max(days[0], shift(day, -7)), end=shift(day, -1))
        n = days_between(base.start, base.end)
        label = "the prior %s (%s)" % ("day" if n == 1 else "%d days" % n, window_text(base.start, base.end))
    y = share(data, data.subset(lambda s: s.day == day), brand)
    b = share(data, data.subset(lambda s: base.start <= s.day <= base.end), brand)
    dl = delta(y, b)

    loss_f = [D.Finding(kind="loss", severity="high" if l.monthly_searches >= HIGH_VOLUME_KEYWORD else "medium",
                        text=_loss_text(l)) for l in lo.losses]
    stock_f = _outage_findings(brand)
    findings = loss_f + stock_f + _data_findings(q, y, day)

    number = "%s held %s of first-screen slots (top 8) on %s" % (brand, pct(y.total), nice_day(day))
    if q.verdict == "untrusted":
        kind, head = "untrusted", "Data checks failed for the latest crawl: the numbers below may be wrong. See data notes."
    elif not y.coverage.searches_measured or y.total is None:
        kind, head = "no_data", "Nothing was measured for %s. No numbers to report." % nice_day(day)
    elif loss_f:
        kind, head = "problem", loss_f[0].text
    elif stock_f:
        kind, head = "problem", stock_f[0].text
    elif dl.total is not None and abs(dl.total) >= CHANGE_MIN_ABS:
        kind = "watch"
        head = "%s, %s vs %s. Not a sustained change yet." % (number, pts(dl.total), label)
    else:
        kind = "stable"
        head = "All stable. %s, %s vs %s." % (number, pts(dl.total) if dl.total is not None else "n/a", label)
    return D.SummaryOut(brand=brand, day=day, headline=head, headline_kind=kind, yesterday=y, baseline=b,
                        baseline_window=base, baseline_label=label, delta=dl, findings=findings,
                        data_verdict=q.verdict)
