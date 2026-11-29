"""Share tools: thin wrappers over the metric services the dashboard uses."""
from typing import Literal, Optional

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.ask_service.dtos import Evidence
from app.ask_service.services.tools import scope as sc
from app.ask_service.services.tools.cells import (CHANGE_COLUMNS, SHARE_COLUMNS, change_cells, measured_cell,
                                                  prefixed, share_cells)
from app.config.thresholds import METRIC_NAME
from app.metrics_service import repos as MR
from app.metrics_service import services as S
from app.metrics_service.services.common import nice_day

DAY = r"^\d{4}-\d{2}-\d{2}$"


class ShareArgs(sc.ScopeArgs):
    start: Optional[str] = Field(None, pattern=DAY, description="YYYY-MM-DD; omit both dates for the latest day")
    end: Optional[str] = Field(None, pattern=DAY)


class TrendArgs(ShareArgs):
    brand: Optional[str] = Field(None, description="default: our brand")


class CompareArgs(sc.ScopeArgs):
    current_start: Optional[str] = Field(None, pattern=DAY, description="omit all four dates for this week vs last week")
    current_end: Optional[str] = Field(None, pattern=DAY)
    baseline_start: Optional[str] = Field(None, pattern=DAY)
    baseline_end: Optional[str] = Field(None, pattern=DAY)


class BreakdownArgs(CompareArgs):
    by: Literal["keyword", "store", "city"]
    brand: Optional[str] = Field(None, description="default: our brand")


class NoArgs(BaseModel):
    pass


def get_morning_summary() -> Evidence:
    sc.load_ref()
    s = S.summary(S.BRAND)
    latest, before = nice_day(s.day), sc.window_label(s.baseline_window)
    return Evidence(
        tool="get_morning_summary", title="Morning summary", scope="%s, %s" % (s.brand, latest),
        columns=["period"] + SHARE_COLUMNS,
        rows=[[latest] + share_cells(s.yesterday), [s.baseline_label] + share_cells(s.baseline),
              ["change, %s vs %s" % (latest, before)] + change_cells(s.delta) + [""]],
        notes=[s.headline] + [f.text for f in s.findings if f.text != s.headline])


def get_share(keyword=None, city=None, store=None, start=None, end=None) -> Evidence:
    s = sc.resolve(keyword, city, store)
    w = sc.single_window(s.ref, start, end)
    data = S.Data(MR.Filters(s.filters.keyword, s.filters.city, s.filters.store_id, w.start, w.end))
    shares = sorted(((b, S.share(data, data.searches, b)) for b in s.ref.brands), key=lambda x: -(x[1].total or 0))
    return Evidence(
        tool="get_share", title=METRIC_NAME, scope="%s, %s" % (s.place, sc.window_label(w)),
        columns=["brand"] + SHARE_COLUMNS + ["measured"],
        rows=[[b] + share_cells(x) + [measured_cell(x)] for b, x in shares],
        must_say=s.notes, notes=s.notes + sc.gap_notes(w.start, w.end))


def compare_periods(keyword=None, city=None, store=None, current_start=None, current_end=None,
                    baseline_start=None, baseline_end=None) -> Evidence:
    s = sc.resolve(keyword, city, store)
    cur, base = sc.two_windows(s.ref, current_start, current_end, baseline_start, baseline_end)
    out = S.competitors(s.filters, cur, base)
    now, before = sc.window_label(cur), sc.window_label(base)
    return Evidence(
        tool="compare_periods", title="%s by brand" % METRIC_NAME, scope="%s, %s vs %s" % (s.place, now, before),
        columns=["brand"] + prefixed(now, SHARE_COLUMNS) + prefixed(before, SHARE_COLUMNS) + CHANGE_COLUMNS
        + ["sustained change since"],
        rows=[[r.brand] + share_cells(r.current) + share_cells(r.baseline) + change_cells(r.delta)
              + [nice_day(r.since) if r.since else "none detected"] for r in out.brands],
        must_say=s.notes, notes=s.notes + sc.gap_notes(min(cur.start, base.start), cur.end))


def get_breakdown(by, brand=None, keyword=None, city=None, store=None, current_start=None, current_end=None,
                  baseline_start=None, baseline_end=None) -> Evidence:
    s = sc.resolve(keyword, city, store)
    b = sc.brand(s.ref, brand)
    cur, base = sc.two_windows(s.ref, current_start, current_end, baseline_start, baseline_end)
    out = S.breakdown(b, by, s.filters, cur, base)
    now, before = sc.window_label(cur), sc.window_label(base)
    return Evidence(
        tool="get_breakdown", title="%s %s by %s" % (b, METRIC_NAME[0].lower() + METRIC_NAME[1:], by),
        scope="%s, %s vs %s" % (s.place, now, before),
        columns=[by] + prefixed(now, SHARE_COLUMNS) + prefixed(before, SHARE_COLUMNS) + CHANGE_COLUMNS
        + ["sustained change since", "rival that gained most"],
        rows=[["%s (%s)" % (r.label, r.group) if r.label else r.group] + share_cells(r.current)
              + share_cells(r.baseline) + change_cells(r.delta)
              + [nice_day(r.since) if r.since else "none detected", r.top_gainer or "none"] for r in out.rows],
        must_say=s.notes, notes=s.notes + sc.gap_notes(min(cur.start, base.start), cur.end))


def get_daily_trend(brand=None, keyword=None, city=None, store=None, start=None, end=None) -> Evidence:
    s = sc.resolve(keyword, city, store)
    b = sc.brand(s.ref, brand)
    w = sc.single_window(s.ref, start or s.ref.days[0], end)
    out = S.trend(b, MR.Filters(s.filters.keyword, s.filters.city, s.filters.store_id, w.start, w.end))
    return Evidence(
        tool="get_daily_trend", title="%s daily share" % b, scope="%s, %s" % (s.place, sc.window_label(w)),
        columns=["day"] + SHARE_COLUMNS + ["measured"],
        rows=[[nice_day(p.day)] + share_cells(p.share) + [measured_cell(p.share)] for p in out.points],
        must_say=s.notes, notes=s.notes + sc.gap_notes(w.start, w.end))


def get_losses() -> Evidence:
    sc.load_ref()
    lo = S.losses(S.BRAND)
    rows = []
    for l in lo.losses:
        g = l.gainer
        rows.append([l.keyword, l.city, l.monthly_searches, nice_day(l.since),
                     sc.window_label(l.before_window), share_cells(l.before)[0],
                     sc.window_label(l.since_window), share_cells(l.since_share)[0]] + change_cells(l.delta)
                    + ([g.brand] + change_cells(g.delta) if g else ["none", "", "", ""])
                    + ["; ".join("%s (%s) at %s (%s) since %s" % (h.title, h.product_id, h.store_name, h.store_id,
                                                                 nice_day(h.out_since)) for h in l.stock) or "none",
                       "; ".join("%s (%s): %s" % (x.store_name, x.store_id, change_cells(x.delta)[0])
                                 for x in l.stores)])
    return Evidence(
        tool="get_losses", title="Where %s lost ground" % lo.brand,
        scope="sustained drops up to %s, biggest first" % nice_day(lo.latest_day),
        columns=["keyword", "city", "monthly searches", "since", "before window", "share before", "since window",
                 "share since"] + CHANGE_COLUMNS + ["rival that gained most"] + prefixed("rival", CHANGE_COLUMNS)
        + ["our products out of stock there", "change by store"],
        rows=rows,
        notes=["%d sustained drops, %d keyword and city pairs stable." % (len(rows), lo.stable_pairs)]
        + ["No search results: %s in %s." % (p.keyword, p.city) for p in lo.no_results_pairs]
        + sc.gap_notes(S.meta().days[0], lo.latest_day))


TOOLS = [
    StructuredTool.from_function(get_morning_summary, args_schema=NoArgs, description=(
        "Our brand overall on the latest day: share, change, headline and findings. Use for 'how are we doing', "
        "'how visible were we yesterday', 'what should I know'.")),
    StructuredTool.from_function(get_share, args_schema=ShareArgs, description=(
        "Every brand's share for ONE period (no comparison), for any keyword / city / store.")),
    StructuredTool.from_function(compare_periods, args_schema=CompareArgs, description=(
        "Every brand's share in one period vs an earlier one, with changes split organic / sponsored. Use for 'up or "
        "down', 'this week', 'who gained'. The earlier period must end before the current one starts.")),
    StructuredTool.from_function(get_breakdown, args_schema=BreakdownArgs, description=(
        "One brand's share per keyword, per store or per city, vs an earlier period. Use for 'which stores / "
        "keywords / cities'.")),
    StructuredTool.from_function(get_daily_trend, args_schema=TrendArgs, description=(
        "One brand's share for each day.")),
    StructuredTool.from_function(get_losses, args_schema=NoArgs, description=(
        "Our sustained drops by keyword and city: since when, which rival gained, and our out-of-stock products "
        "there. Use for 'where did we lose ground' and 'why did we drop'.")),
]
