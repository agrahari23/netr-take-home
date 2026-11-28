"""Check 4: duplicate stores. Two store ids whose first page is identical in (almost) every search
are the same store underneath; keep one so it isn't counted twice.

Response store_id can't catch this (an alias answers with its own id), so it's found from the data.
"""
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from sqlalchemy import update

from app.checks_service.report import Report
from app.config.db import session_scope
from app.config.thresholds import ALIAS_MIN_COMPARISONS, ALIAS_MIN_IDENTICAL  # module-level names: tests can override
from app.models import Store


def _fingerprint(rs) -> tuple:
    return tuple(sorted((r.position, r.product_id, r.price, r.in_stock, r.sponsored) for r in rs if r.page == 1))


def find_duplicates(rows, cov, min_comparisons: Optional[int] = None,
                    min_identical: Optional[float] = None) -> List[Tuple[str, str, int, int]]:
    """Pure detection, no side effects. Returns [(duplicate, kept_as, identical, shared)].
    Rule: over the searches BOTH stores have measured (>= min_comparisons of them), page 1 is
    identical in >= min_identical of them. The lower store id is kept."""
    min_comparisons = ALIAS_MIN_COMPARISONS if min_comparisons is None else min_comparisons
    min_identical = ALIAS_MIN_IDENTICAL if min_identical is None else min_identical
    by_store = defaultdict(dict)
    for (st, kw, d), rs in rows.items():
        if cov.get((st, kw, d), {}).get("first_screen_ok"):
            f = _fingerprint(rs)
            if f:
                by_store[st][(kw, d)] = f
    ids = sorted(by_store)
    kept: Dict[str, str] = {}
    out = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if b in kept:
                continue
            shared = set(by_store[a]) & set(by_store[b])
            if len(shared) < min_comparisons:
                continue
            same = sum(by_store[a][x] == by_store[b][x] for x in shared)
            if same / len(shared) >= min_identical:
                kept[b] = kept.get(a, a)
                out.append((b, kept[b], same, len(shared)))
    return out


def aliases(stores, rows, cov, rep: Report) -> Dict[str, str]:
    """Detect, report, and save to stores.canonical_store_id. Returns {duplicate: counted_as}."""
    found: Dict[str, str] = {}
    for b, keep, same, shared in find_duplicates(rows, cov):
        found[b] = keep
        sa, sb = stores[keep], stores[b]
        geo = " Same coordinates." if (sa.lat, sa.lng) == (sb.lat, sb.lng) else ""
        rep.add("duplicate_store", "warn",
                "%s (%s) returned identical results to %s (%s) in %d/%d searches.%s Counting it once, as %s."
                % (b, sb.name, keep, sa.name, same, shared, geo, keep), "store=%s" % b)
    with session_scope() as s:
        s.execute(update(Store).values(canonical_store_id=None))  # recompute from scratch each run
        for dup, keep in found.items():
            s.execute(update(Store).where(Store.store_id == dup).values(canonical_store_id=keep))
    if not found:
        rep.add("duplicate_store", "pass", "no two stores return identical results")
    return found
