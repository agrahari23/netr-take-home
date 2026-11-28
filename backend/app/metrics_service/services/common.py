"""Constants, formatting helpers and time windows used across the metric services."""
from datetime import date, timedelta
from typing import Optional, Tuple

from app.metrics_service import dtos as D
from app.metrics_service import repos as R

from app.config.thresholds import (CHANGE_MIN_ABS, CHANGE_MIN_SIGMA, FINDING_MIN_DROP,  # noqa: F401 (re-exported)
                                   HIGH_VOLUME_KEYWORD, OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS)

BRAND = "Peakfuel"

SearchKey = Tuple[str, str, str]  # store, keyword, day


def shift(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def pct(x: Optional[float]) -> str:
    return "n/a" if x is None else "%.0f%%" % (100 * x)


def pts(x: Optional[float]) -> str:
    return "n/a" if x is None else "%+.0f pts" % (100 * x)


def nice_day(d: str) -> str:
    dt = date.fromisoformat(d)
    return dt.strftime("%b ") + str(dt.day)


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
