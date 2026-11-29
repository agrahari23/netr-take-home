"""Decide what one HTTP response means. Pure functions, no I/O, so they're easy to test.

Every response falls into exactly one outcome. The crawler only stores rows for OK / EMPTY.
"""
import json
from dataclasses import dataclass, field
from typing import List, Optional

PAGE_SIZE = 8
MAX_PAGES = 3

# outcome -> (retryable, terminal job status if retries run out)
OK = "ok"                      # valid page with rows
EMPTY = "empty"                # valid, total == 0: the search really has no results
SOFT_EMPTY = "soft_empty"      # 200, results [], no `total`: a failure in disguise
ECHO_MISMATCH = "echo_mismatch"  # response is for a different store/keyword/day/page
SHORT_PAGE = "short_page"      # row count doesn't match what `total` promises for this page
BAD_ROWS = "bad_rows"          # rows missing fields / wrong types / wrong positions
BAD_JSON = "bad_json"
RATE_LIMITED = "rate_limited"  # 429: doesn't count as an attempt
HTTP_5XX = "http_5xx"
HTTP_4XX = "http_4xx"          # 400/404: our request is wrong, retrying won't help
TIMEOUT = "timeout"            # also connection errors

RETRYABLE = {SOFT_EMPTY, ECHO_MISMATCH, SHORT_PAGE, BAD_ROWS, BAD_JSON, RATE_LIMITED, HTTP_5XX, TIMEOUT}
# Bad *data* ends as 'rejected'; failure to *get* data ends as 'failed'.
REJECT_OUTCOMES = {ECHO_MISMATCH, BAD_ROWS, SHORT_PAGE}
# 'Couldn't get it this time': a page that failed with one of these is worth a second round later.
TEMPORARY_OUTCOMES = RETRYABLE - REJECT_OUTCOMES - {RATE_LIMITED}

_ROW_FIELDS = {"position": int, "product_id": str, "brand": str, "in_stock": bool, "sponsored": bool}


@dataclass
class Verdict:
    outcome: str
    detail: Optional[str] = None
    total: Optional[int] = None
    rows: List[dict] = field(default_factory=list)

    @property
    def accepted(self) -> bool:
        return self.outcome in (OK, EMPTY)


def expected_rows(total: int, page: int) -> int:
    return max(0, min(PAGE_SIZE, total - (page - 1) * PAGE_SIZE))


def pages_needed(total: int) -> int:
    """From page 1's `total`; never from has_next (soft failures lie about it)."""
    return min(MAX_PAGES, -(-total // PAGE_SIZE))  # ceil


def classify(store: str, keyword: str, day: str, page: int,
             http_status: Optional[int], body: Optional[str]) -> Verdict:
    if http_status is None:
        return Verdict(TIMEOUT)
    if http_status == 429:
        return Verdict(RATE_LIMITED)
    if http_status >= 500:
        return Verdict(HTTP_5XX, "http %d" % http_status)
    if http_status != 200:
        return Verdict(HTTP_4XX, "http %d" % http_status)

    try:
        data = json.loads(body or "")
    except ValueError:
        return Verdict(BAD_JSON)
    if not isinstance(data, dict) or not isinstance(data.get("results"), list):
        return Verdict(BAD_JSON, "no results list")

    # Soft failure: the API contract says `total` is always present on a valid response.
    total = data.get("total")
    if "total" not in data or not isinstance(total, int) or isinstance(total, bool) or total < 0:
        return Verdict(SOFT_EMPTY, "total missing/invalid")

    # Is this response actually about what we asked for? (the 'moved store' trap)
    echo = {"store_id": store, "keyword": keyword, "day": day, "page": page}
    wrong = {k: data.get(k) for k, v in echo.items() if data.get(k) != v}
    if wrong:
        return Verdict(ECHO_MISMATCH, "asked %s, got %s" % ({k: echo[k] for k in wrong}, wrong), total)

    results = data["results"]
    want = expected_rows(total, page)
    if len(results) != want:
        return Verdict(SHORT_PAGE, "total=%d page=%d expected %d rows, got %d" % (total, page, want, len(results)), total)

    first = (page - 1) * PAGE_SIZE + 1
    for i, r in enumerate(results):
        if not isinstance(r, dict):
            return Verdict(BAD_ROWS, "row %d not an object" % i, total)
        for k, typ in _ROW_FIELDS.items():
            v = r.get(k)
            if not isinstance(v, typ) or (typ is int and isinstance(v, bool)):
                return Verdict(BAD_ROWS, "row %d field %s=%r" % (i, k, v), total)
        if r["position"] != first + i:
            return Verdict(BAD_ROWS, "row %d position %d, expected %d" % (i, r["position"], first + i), total)
    if len({r["product_id"] for r in results}) != len(results):
        return Verdict(BAD_ROWS, "duplicate product_id on page", total)

    return Verdict(EMPTY if total == 0 else OK, None, total, results)
