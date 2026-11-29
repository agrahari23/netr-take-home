"""Turn the model's arguments into validated filters and windows.

Values are checked with the same rules as the API (metrics_service deps.Ref). A wrong keyword is an error
the model must fix, never an empty result that looks like 'zero visibility'.
"""
from typing import List, NamedTuple, Optional

from fastapi import HTTPException
from pydantic import BaseModel, Field

from app.metrics_service import dtos as MD
from app.metrics_service import repos as MR
from app.metrics_service import services as S
from app.metrics_service.controllers.deps import Ref, resolve_windows
from app.metrics_service.services.common import window_text


class ToolInputError(ValueError):
    """Bad arguments. The message goes back to the model so it can correct the call."""


class ScopeArgs(BaseModel):
    keyword: Optional[str] = Field(None, description="one tracked search keyword; omit for all")
    city: Optional[str] = Field(None, description="omit for all cities")
    store: Optional[str] = Field(None, description="store id or exact store name; omit for all stores")


class Scope(NamedTuple):
    ref: Ref
    filters: MR.Filters
    place: str              # 'protein bar, Bengaluru'
    notes: List[str]        # e.g. 'S07 is the same store as S03'


def _match(value: Optional[str], known) -> Optional[str]:
    """Case-insensitive match; an unknown value is returned as-is so Ref can reject it by name."""
    if value is None or not value.strip():
        return None
    v = value.strip()
    return next((k for k in known if k.lower() == v.lower()), v)


def load_ref() -> Ref:
    try:
        return Ref()
    except HTTPException as e:
        raise ToolInputError(e.detail)


def check(fn, *args):
    """Run a Ref validator, turning its HTTP error into one the model can act on."""
    try:
        return fn(*args)
    except HTTPException as e:
        raise ToolInputError(e.detail)


def brand(ref: Ref, name: Optional[str]) -> str:
    return check(ref.brand, _match(name, ref.brands) or S.BRAND)


def store(ref: Ref, value: Optional[str]):
    """(canonical store id, note). A duplicate store is answered with the store it duplicates, and says so."""
    stores = {s["store_id"]: s for s in MR.stores(include_duplicates=True)}
    by_name = {(s["name"] or "").lower(): sid for sid, s in stores.items()}
    sid = _match(value, stores)
    sid = by_name.get((sid or "").lower(), sid)
    if sid in ref.dupes:
        kept = ref.dupes[sid]
        return kept, "%s (%s) is a duplicate of %s (%s), so these are the numbers for %s." % (
            stores[sid]["name"], sid, stores[kept]["name"], kept, kept)
    return check(ref.store, sid), None


def resolve(keyword: Optional[str] = None, city: Optional[str] = None, store_value: Optional[str] = None) -> Scope:
    ref = load_ref()
    kw = check(ref.keyword, _match(keyword, ref.keywords))
    ct = check(ref.city, _match(city, ref.cities))
    sid, note = store(ref, store_value)
    names = {s["store_id"]: s for s in MR.stores()}
    if sid and ct and names[sid]["city"] != ct:
        raise ToolInputError("store %s is in %s, not %s" % (sid, names[sid]["city"], ct))
    place = "%s (%s)" % (names[sid]["name"], sid) if sid else (ct or "all stores")
    return Scope(ref, MR.Filters(keyword=kw, city=ct, store_id=sid),
                 "%s, %s" % (kw or "all keywords", place), [note] if note else [])


def single_window(ref: Ref, start: Optional[str], end: Optional[str]) -> MD.Window:
    """Default: the latest day. With only a start, up to the latest day."""
    end = end or (ref.days[-1] if start else None)
    start, end = start or end or ref.days[-1], end or ref.days[-1]
    check(ref.window, start, end)
    return MD.Window(start=start, end=end)


def two_windows(ref: Ref, current_start, current_end, baseline_start, baseline_end):
    """Default: the last 7 days vs the 7 before. Clipped to the data, so labels never name days we don't have."""
    cur, base = check(resolve_windows, ref, current_start, current_end, baseline_start, baseline_end, 7)
    first = ref.days[0]
    return (MD.Window(start=max(cur.start, first), end=cur.end), MD.Window(start=max(base.start, first), end=base.end))


def window_label(w: MD.Window) -> str:
    return window_text(w.start, w.end)


def gap_notes(start: str, end: str, below_first_screen: bool = False) -> List[str]:
    """What wasn't (fully) measured between these days.

    A partial search (top 8 only) doesn't change a share. Tools that also read positions 9+ pass
    below_first_screen=True, because it can change their results."""
    out = []
    for n in S.quality().notes:
        if n.kind not in ("missing", "partial") or not start <= n.day <= end:
            continue
        if n.kind == "partial" and below_first_screen:
            out.append("%s. Positions 9 and below weren't collected there, so results that use them could be wrong, "
                       "and counts that include them are too low." % n.short)
        elif n.kind == "partial":
            out.append("%s. This doesn't affect shares, which only use the top 8." % n.short)
        else:
            out.append(n.text)
    return out
