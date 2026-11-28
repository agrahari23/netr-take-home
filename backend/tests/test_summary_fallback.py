"""The headline on a day when nothing is wrong, and when the data can't be trusted.

Fixture: one store (S1 Alpha, Bengaluru), one keyword (protein bar), 3 identical days:
  1 PF1(sp)  2 BR1  ->  PF sponsored 1/2 = 0.50 every day.
"""
import pytest
from fastapi.testclient import TestClient

from tests.conftest import reset_db, run_crawl
from tests.fake_quickshelf import FakeQuickShelf, row

DAYS = ["2026-11-01", "2026-11-02", "2026-11-03"]


@pytest.fixture(scope="module")
def client():
    with pytest.MonkeyPatch.context() as mp:
        import app.crawl_service.worker as W
        mp.setattr(W, "backoff", lambda a: 0)
        reset_db()
        serp = [row("PF1", "Peakfuel", sponsored=True), row("BR1", "Brawn")]
        fake = FakeQuickShelf([{"store_id": "S1", "name": "Alpha", "city": "Bengaluru", "lat": 1, "lng": 1}],
                              {"protein bar": 3000}, {("S1", "protein bar", d): serp for d in DAYS})
        run_crawl(fake, DAYS[0], DAYS[-1])
        from app.checks_service.runner import run as run_checks
        run_checks(refetch_n=0, quiet=True)
        from app.main import app
        with TestClient(app) as c:
            yield c


def test_nothing_wrong_says_all_stable_with_the_number(client):
    s = client.get("/api/summary").json()
    # D3 = 0.50; baseline = prior days available (D1-D2) = 0.50; delta 0 -> stable.
    assert s["headline_kind"] == "stable"
    assert s["headline"] == ("All stable. Peakfuel held 50% of first-screen slots (top 8) on Nov 3, "
                             "+0 pts vs the prior 2 days (Nov 1-2).")
    assert s["findings"] == []
    assert client.get("/api/losses").json() == {"brand": "Peakfuel", "latest_day": "2026-11-03",
                                                 "losses": [], "stable_pairs": 1, "no_results_pairs": []}


def test_untrusted_data_replaces_the_headline(client):
    """If the latest check run says 'untrusted', the page must not present numbers as fact."""
    from app.config.db import session_scope
    from app.models import CheckRun, utcnow
    with session_scope() as s:
        s.add(CheckRun(finished_at=utcnow(), verdict="untrusted"))
    s = client.get("/api/summary").json()
    assert s["headline_kind"] == "untrusted"
    assert s["headline"].startswith("Data checks failed")
