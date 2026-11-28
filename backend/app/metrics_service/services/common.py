"""Constants, formatting helpers and time windows used across the metric services."""
from datetime import date, timedelta
from typing import List, Optional, Tuple

from app.config.thresholds import (CHANGE_MIN_ABS, CHANGE_MIN_SIGMA, FINDING_MIN_DROP,  # noqa: F401 (re-exported)
                                   HIGH_VOLUME_KEYWORD, OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS)
from app.metrics_service import dtos as D
from app.metrics_service import repos as R

BRAND = "Peakfuel"

SearchKey = Tuple[str, str, str]  # store, keyword, day


def shift(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def pct(x: Optional[float]) -> str:
    return "n/a" if x is None else "%.0f%%" % (100 * x)


def pts_int(n: int, signed: bool = True) -> str:
    """Whole points: '+20 pts', '-1 pt', '+0 pts'."""
    unit = "pt" if abs(n) == 1 else "pts"
    return ("%+d %s" if signed else "%d %s") % (n, unit)


def pts(x: Optional[float]) -> str:
    return "n/a" if x is None else pts_int(int(round(100 * x)))


def apportion(total: float, parts: List[float]) -> Tuple[int, List[int]]:
    """Round to whole points so the parts ADD UP to the rounded total (largest-remainder).
    e.g. total 26.1 = organic 24.6 + sponsored 1.5 -> 26 = 25 + 1 (not 25 + 2 = 27).
    Works for signed changes too. Inputs are fractions (0.261), outputs whole points."""
    target = int(round(100 * total))
    raw = [100 * p for p in parts]
    out = [int(round(r)) for r in raw]
    diff = target - sum(out)
    step = 1 if diff > 0 else -1
    while diff:
        # nudge the part whose rounding moved it furthest the other way
        i = max(range(len(out)), key=lambda j: (raw[j] - out[j]) * step)
        out[i] += step
        diff -= step
    return target, out


def nice_day(d: str) -> str:
    dt = date.fromisoformat(d)
    return dt.strftime("%b ") + str(dt.day)


def window_text(start: str, end: str) -> str:
    """'Nov 4' / 'Nov 4-10' / 'Oct 28-Nov 3'"""
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if a == b:
        return nice_day(start)
    if (a.year, a.month) == (b.year, b.month):
        return "%s-%d" % (nice_day(start), b.day)
    return "%s-%s" % (nice_day(start), nice_day(end))


def days_between(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days + 1


def latest_day() -> Optional[str]:
    ds = R.days()
    return ds[-1] if ds else None


def default_windows(cur_end: Optional[str] = None, cur_days: int = 7,
                    cur_start: Optional[str] = None, base_start: Optional[str] = None,
                    base_end: Optional[str] = None) -> Tuple[D.Window, D.Window]:
    """Default: the last 7 days vs the 7 days before them."""
    cur_end = cur_end or latest_day()
    cur_start = cur_start or shift(cur_end, -(cur_days - 1))
    span = (date.fromisoformat(cur_end) - date.fromisoformat(cur_start)).days + 1
    base_end = base_end or shift(cur_start, -1)
    base_start = base_start or shift(base_end, -(span - 1))
    return D.Window(start=cur_start, end=cur_end), D.Window(start=base_start, end=base_end)
