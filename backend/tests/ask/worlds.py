"""The hand-checked fixtures the ask-box tests run on, built through the REAL crawler and checks.

  story  tests/test_summary.py      6 days: one drop (protein bar, Bengaluru, Nov 4), Brawn gains, one outage
  gaps   tests/test_metrics_api.py  2 days: a duplicate store, an unmeasured search, no results, a partial search
  weeks  the story over 14 days: Nov 1-10 look like its Nov 1-3, and Nov 11-14 like its Nov 4-6
Each file's docstring lists every row, so every expected number here can be checked by hand.
"""
from contextlib import contextmanager

import pytest

from tests import test_metrics_api as gaps
from tests import test_summary as story
from tests.conftest import reset_db, run_crawl
from tests.fake_quickshelf import FakeQuickShelf


@contextmanager
def build(name: str):
    with pytest.MonkeyPatch.context() as mp:
        import app.checks_service.checks.duplicates as dup
        import app.crawl_service.worker as W
        from app.checks_service.runner import run as run_checks
        mp.setattr(W, "backoff", lambda a: 0)
        mp.setattr(W, "retry_after", lambda r: 0.001)
        reset_db()
        if name == "story":
            run_crawl(FakeQuickShelf(story.STORES, story.KEYWORDS, story._serps()), story.DAYS[0], story.DAYS[-1])
        elif name == "weeks":
            days = ["2026-11-%02d" % i for i in range(1, 15)]
            serps = {(s, k, d): rows for (s, k, like), rows in story._serps().items() for i, d in enumerate(days)
                     if like == (story.DAYS[0] if i < 10 else story.DAYS[3])}
            run_crawl(FakeQuickShelf(story.STORES, story.KEYWORDS, serps), days[0], days[-1])
        else:
            mp.setattr(dup, "ALIAS_MIN_COMPARISONS", 4)
            fake = FakeQuickShelf(gaps.STORES, gaps.KEYWORDS, gaps.SERPS)
            fake.always(("S2", "oats", gaps.D1, 1), FakeQuickShelf.moved("S9", gaps.GHOST))
            fake.always(("S2", "protein bar", gaps.D2, 2), FakeQuickShelf.status(502))
            run_crawl(fake, gaps.D1, gaps.D2)
        run_checks(refetch_n=0, quiet=True)
        yield name
