"""Plain-words data notes for the brand manager. The raw check output stays in /api/quality `checks`.

Each note says what was affected AND whether it changes any number on the page.
"""
from typing import List, Optional

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service.services.common import nice_day


def _plural(n: int, word: str, plural: Optional[str] = None) -> str:
    return "%d %s" % (n, word if n == 1 else (plural or word + "s"))


def data_notes(verdict: Optional[str], stores_total: int) -> List[D.DataNote]:
    notes: List[D.DataNote] = []
    if verdict == "untrusted":
        notes.append(D.DataNote(kind="untrusted", text="Data checks failed for the latest crawl: numbers may be wrong. "
                                                       "Don't act on them until the crawl is re-run."))
    for g in R.coverage_gaps_by_day():
        day = nice_day(g["day"])
        if g["stores_missing"]:
            notes.append(D.DataNote(kind="missing", day=g["day"], text=(
                "%s: at %d of %d stores, %s %s measured. %s left out of every number, not counted as zero."
                % (day, g["stores_missing"], stores_total, _plural(g["searches_missing"], "search", "searches"),
                   "wasn't" if g["searches_missing"] == 1 else "weren't",
                   "It's" if g["searches_missing"] == 1 else "They're")),
                short="%s: %s not measured at %d of %d stores" % (
                    day, _plural(g["searches_missing"], "search", "searches"), g["stores_missing"], stores_total)))
        if g["stores_partial"]:
            notes.append(D.DataNote(kind="partial", day=g["day"], text=(
                "%s: at %d of %d stores only the top 8 were collected. Share numbers aren't affected (they only use "
                "the top 8). Out-of-stock checks use lower positions too, so an outage around this day could be missed "
                "or wrong." % (day, g["stores_partial"], stores_total)),
                short="%s: top 8 only at %d of %d stores" % (day, g["stores_partial"], stores_total)))
    for d in R.duplicate_store_names():
        notes.append(D.DataNote(kind="duplicate", text=(
            "%s (%s) shows exactly the same results as %s (%s), so it's the same store: counted once."
            % (d["name"], d["store_id"], d["kept_name"], d["kept_id"]))))
    notes.append(D.DataNote(kind="not_available", text=(
        "Not available from the platform: units in stock (only in/out), sales and ad spend.")))
    return notes
