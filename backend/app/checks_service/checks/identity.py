"""Check 3: response identity. Pages the crawler rejected for being about the wrong store/keyword/day/page."""
from collections import defaultdict

from app.checks_service.report import Report


def rejected(jobs, rep: Report) -> int:
    rej = [k for k, j in jobs.items() if j.status == "rejected"]
    if not rej:
        rep.add("response_identity", "pass",
                "every stored page was for the store/keyword/day/page requested (no 'moved' data)")
        return 0
    by = defaultdict(list)
    for k in rej:
        by[(k[0], k[2])].append(k)
    for (st, d), keys in sorted(by.items()):
        first = keys[0]
        rep.add("response_identity", "fail", "%d page(s) rejected, e.g. %s p%d: %s"
                % (len(keys), first[1], first[3], jobs[first].last_error), "store=%s day=%s" % (st, d))
    return len(rej)
