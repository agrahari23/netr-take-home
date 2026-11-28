"""Check 5: re-fetch sample. Results are deterministic, so a random sample re-fetched from the
source must match what's stored exactly. Catches wrong-but-plausible data no internal check can."""
import random
import time
from collections import defaultdict
from typing import Optional

import httpx

from app.checks_service.report import Report
from app.crawl_service import validate as V

MAX_TRIES = 8
PACE_SECONDS = 0.15  # stay well under the rate limit


def _stored_pages(rows):
    stored = defaultdict(list)
    for (st, kw, d), rs in rows.items():
        for r in rs:
            stored[(st, kw, d, r.page)].append((r.position, r.product_id, r.brand, r.price, r.mrp, r.in_stock, r.sponsored))
    return stored


def _fetch(c: httpx.Client, st, kw, d, p) -> Optional[V.Verdict]:
    v = None
    for _ in range(MAX_TRIES):
        time.sleep(PACE_SECONDS)
        try:
            r = c.get("/v1/search", params={"store": st, "keyword": kw, "day": d, "page": p})
            v = V.classify(st, kw, d, p, r.status_code, r.text)
        except httpx.HTTPError:
            v = V.Verdict(V.TIMEOUT)
        if v.accepted:
            return v
        if v.outcome == V.RATE_LIMITED:
            time.sleep(float(r.headers.get("Retry-After", "1")))
    return None


def refetch(jobs, rows, n: int, base_url: str, rep: Report, seed: int) -> Optional[int]:
    """Returns the number of pages that differ, or None if the check couldn't run."""
    if n <= 0:
        rep.add("refetch_sample", "warn", "skipped (--refetch 0): stored data NOT re-verified against the source")
        return None
    done = sorted(k for k, j in jobs.items() if j.status == "done" and (j.total_reported or 0) > 0)
    sample = random.Random(seed).sample(done, min(n, len(done)))
    stored = _stored_pages(rows)
    same = diff = unreachable = 0
    examples = []
    try:
        with httpx.Client(base_url=base_url, timeout=12.0) as c:
            c.get("/health").raise_for_status()
            for k in sample:
                v = _fetch(c, *k)
                if v is None:
                    unreachable += 1
                    continue
                fresh = sorted((x["position"], x["product_id"], x["brand"], x.get("price"), x.get("mrp"),
                                x["in_stock"], x["sponsored"]) for x in v.rows)
                if fresh == sorted(stored[k]):
                    same += 1
                else:
                    diff += 1
                    examples.append("%s/%s/%s p%d" % k)
    except httpx.HTTPError as e:
        rep.add("refetch_sample", "warn", "source not reachable at %s (%r): stored data NOT re-verified" % (base_url, e))
        return None
    status = "fail" if diff else ("warn" if unreachable else "pass")
    rep.add("refetch_sample", status, "re-fetched %d random stored pages: %d identical, %d different, %d couldn't be fetched%s"
            % (len(sample), same, diff, unreachable, (" e.g. " + ", ".join(examples[:5])) if examples else ""))
    return diff
