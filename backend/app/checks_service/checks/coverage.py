"""Check 1: coverage. Rebuild serp_coverage and say exactly what was and wasn't measured."""
from collections import defaultdict
from typing import Dict

from sqlalchemy import delete

from app.checks_service.loader import Key
from app.checks_service.report import Report
from app.config.db import session_scope
from app.crawl_service import validate as V
from app.models import SerpCoverage

_GAP_TEXT = {"partial": "only page 1 collected: positions 1-8 measured, 9-24 NOT measured",
             "failed": "page 1 failed: NOT MEASURED (shown as 'no data', never zero)",
             "pending": "not crawled yet"}


def _coverage_row(jobs, st, kw, d, j1) -> dict:
    c = {"store_id": st, "keyword": kw, "day": d, "total": None, "pages_expected": None,
         "pages_ok": 0, "pages_failed": 0, "first_screen_ok": False}
    if j1.status != "done":
        c["status"] = "failed" if j1.status in ("failed", "rejected") else "pending"
        c["pages_failed"] = int(c["status"] == "failed")
        return c
    total = j1.total_reported
    exp = V.pages_needed(total)
    pages = [jobs.get((st, kw, d, p)) for p in range(1, exp + 1)]
    ok = sum(1 for j in pages if j is not None and j.status == "done")
    bad = sum(1 for j in pages if j is not None and j.status in ("failed", "rejected"))
    c.update(total=total, pages_expected=exp, pages_ok=ok, pages_failed=bad, first_screen_ok=True)
    c["status"] = "empty" if total == 0 else "complete" if ok == exp else "partial" if bad else "pending"
    return c


def build_coverage(jobs, rep: Report) -> Dict[Key, dict]:
    cov: Dict[Key, dict] = {(st, kw, d): _coverage_row(jobs, st, kw, d, j1)
                            for (st, kw, d, p), j1 in jobs.items() if p == 1}

    with session_scope() as s:
        s.execute(delete(SerpCoverage))
        s.bulk_insert_mappings(SerpCoverage, list(cov.values()))

    n = defaultdict(int)
    for c in cov.values():
        n[c["status"]] += 1
    rep.add("coverage", "pass" if n["failed"] == n["partial"] == n["pending"] == 0 else "warn",
            "%d searches: %s" % (len(cov), ", ".join("%s=%d" % kv for kv in sorted(n.items()))))

    # Group gaps by (store, day) so the page can say one readable sentence per gap.
    groups = defaultdict(list)
    for c in cov.values():
        if c["status"] in _GAP_TEXT:
            groups[(c["status"], c["store_id"], c["day"])].append(c["keyword"])
    for (status, st, d), kws in sorted(groups.items()):
        errs = {jobs[(st, kw, d, p)].last_error for kw in kws for p in (1, 2, 3)
                if (st, kw, d, p) in jobs and jobs[(st, kw, d, p)].last_error}
        rep.add("coverage", "fail" if status == "failed" else "warn",
                "%d keyword(s) %s [%s]" % (len(kws), _GAP_TEXT[status], "; ".join(sorted(errs))[:120]),
                "store=%s day=%s" % (st, d))

    empties = defaultdict(set)
    for c in cov.values():
        if c["status"] == "empty":
            empties[c["keyword"]].add(c["store_id"])
    for kw, sts in sorted(empties.items()):
        rep.add("coverage", "pass", "returned 0 results (total=0): measured, genuinely empty, not a failure",
                "keyword=%s stores=%s" % (kw, ",".join(sorted(sts))))
    return cov
