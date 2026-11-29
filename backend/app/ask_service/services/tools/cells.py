"""Format metric values exactly as the page shows them, so the model copies numbers and never does maths."""
from typing import List

from app.metrics_service import dtos as MD
from app.metrics_service.services.common import apportion, pct, pts_int

_STATE = {"no_results": "no search results", "not_measured": "not measured"}

# "in stock" alone was read as "18% of our listings were in stock". It's a share of ALL slots, like the total.
SHARE_COLUMNS = ["total share", "organic share", "sponsored share", "share counting only in-stock slots"]
CHANGE_COLUMNS = ["change", "organic change", "sponsored change"]


def prefixed(prefix: str, columns: List[str]) -> List[str]:
    return ["%s %s" % (prefix, c) for c in columns]


def share_cells(s: MD.Share) -> List[str]:
    """total / organic / sponsored / in stock. Never '0%' for something that wasn't measured."""
    if s.state != "ok":
        return [_STATE[s.state]] * 4
    total, (organic, sponsored) = apportion(s.total, [s.organic, s.sponsored])
    return ["%d%%" % total, "%d%%" % organic, "%d%%" % sponsored, pct(s.in_stock)]


def _change(n: int) -> str:
    return "no change (0 pts)" if n == 0 else "%s %s" % ("up" if n > 0 else "down", pts_int(abs(n), signed=False))


def change_cells(d: MD.Delta) -> List[str]:
    if d.total is None:
        return ["can't compare"] * 3
    total, (organic, sponsored) = apportion(d.total, [d.organic, d.sponsored])
    return [_change(total), _change(organic), _change(sponsored)]


def measured_cell(s: MD.Share) -> str:
    return "%d of %d searches" % (s.coverage.searches_measured, s.coverage.searches_expected)
