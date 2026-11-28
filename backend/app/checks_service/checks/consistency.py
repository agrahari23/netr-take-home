"""Check 2: page consistency. Pages of one search must agree with each other and with `total`."""
from app.checks_service.report import Report
from app.crawl_service import validate as V

MAX_REPORTED = 50


def _done_pages(jobs, st, kw, d, expected):
    return [p for p in range(1, expected + 1)
            if jobs.get((st, kw, d, p)) is not None and jobs[(st, kw, d, p)].status == "done"]


def _expected_positions(total, pages):
    return sorted(pos for p in pages
                  for pos in range((p - 1) * V.PAGE_SIZE + 1, (p - 1) * V.PAGE_SIZE + 1 + V.expected_rows(total, p)))


def page_consistency(jobs, rows, cov, rep: Report) -> int:
    """Returns the number of searches with problems."""
    problems = []
    for key, c in cov.items():
        if c["status"] in ("failed", "pending", "empty"):
            continue
        st, kw, d = key
        done = _done_pages(jobs, st, kw, d, c["pages_expected"])
        totals = {jobs[(st, kw, d, p)].total_reported for p in done}
        if len(totals) > 1:
            problems.append((key, "pages disagree on total: %s" % sorted(totals)))
        got = sorted(r.position for r in rows.get(key, []))
        want = _expected_positions(c["total"], done)
        if got != want:
            missing, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
            problems.append((key, "positions missing %s, unexpected %s, repeated %s"
                             % (missing, extra, sorted({x for x in got if got.count(x) > 1}))))
        pids = [r.product_id for r in rows.get(key, [])]
        if len(pids) != len(set(pids)):
            problems.append((key, "same product appears twice across pages"))
    if not problems:
        rep.add("page_consistency", "pass", "every search: totals agree across pages, positions 1..N contiguous, no repeats")
    for (st, kw, d), msg in problems[:MAX_REPORTED]:
        rep.add("page_consistency", "fail", msg, "store=%s keyword=%s day=%s" % (st, kw, d))
    return len(problems)
