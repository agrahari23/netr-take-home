"""Outage detection.

Agreed rule (app/config/thresholds.py; evidence: scripts/outage_sim.py, README "Outage rule"):
  * unit = one product at one store; no minimum number of stores
  * a day is OUT only if every sighting that day was out of stock
  * a day with no sightings breaks the streak (not seen = not measured)
  * outage = >= 2 consecutive OUT days AND >= 4 OUT sightings across them
"""
import pytest
from fastapi.testclient import TestClient

from app.config import thresholds as T
from app.metrics_service.services.stock import Run, detect_runs
from tests.conftest import reset_db, run_crawl
from tests.fake_quickshelf import FakeQuickShelf, row


def test_thresholds_are_the_agreed_rule():
    """If you change these, update the README table (python scripts/outage_sim.py) and this test."""
    assert (T.OUTAGE_MIN_DAYS, T.OUTAGE_MIN_SIGHTINGS) == (2, 4)


# ======================================================================= the rule, as a pure function
# daily = {day: (times seen, times out of stock)} for one product at one store

def test_p062_case__seen_once_a_day_out_3_days_is_noise_not_an_outage():
    """The real false alarm we saw: P062 at S05, seen once a day, out 3 days running.
    3 days >= 2, but only 3 out sightings < 4 -> not flagged. (Chance from 8% noise: 0.08^3 = 5e-4.)"""
    daily = {"2026-11-09": (1, 1), "2026-11-10": (1, 1), "2026-11-11": (1, 1), "2026-11-12": (1, 0)}
    assert detect_runs(daily) == []


def test_p001_case__seen_twice_a_day_out_2_days_is_an_outage():
    """The real outage: P001 at S04, seen twice a day (protein bar + energy bar), out from Nov 11.
    On Nov 12 it has 2 out days and 2+2 = 4 out sightings -> flagged on day 2."""
    daily = {"2026-11-10": (2, 0), "2026-11-11": (2, 2), "2026-11-12": (2, 2)}
    assert detect_runs(daily) == [Run("2026-11-11", "2026-11-12", days=2, sightings=4)]


def test_two_days_with_only_three_out_sightings_is_not_enough():
    # 2 + 1 = 3 out sightings < 4
    assert detect_runs({"2026-11-01": (2, 2), "2026-11-02": (1, 1)}) == []


def test_one_day_is_never_an_outage_however_many_sightings():
    # 6 out sightings, but 1 day < 2
    assert detect_runs({"2026-11-01": (6, 6), "2026-11-02": (6, 0)}) == []


def test_mixed_day_is_not_out():
    """Seen twice, out once: the two searches disagree, so the day is NOT out (it breaks the streak)."""
    daily = {"2026-11-01": (2, 2), "2026-11-02": (2, 1), "2026-11-03": (2, 2)}
    assert detect_runs(daily) == []


def test_unseen_day_breaks_the_streak():
    """Out on day 1 and day 3 (4 out sightings in total) but not seen on day 2: unmeasured, not out."""
    daily = {"2026-11-01": (2, 2), "2026-11-03": (2, 2)}
    assert detect_runs(daily) == []


def test_separate_runs_are_reported_separately():
    daily = {"2026-11-01": (2, 2), "2026-11-02": (2, 2), "2026-11-03": (2, 0),
             "2026-11-04": (2, 2), "2026-11-05": (2, 2), "2026-11-06": (2, 2)}
    assert detect_runs(daily) == [Run("2026-11-01", "2026-11-02", 2, 4), Run("2026-11-04", "2026-11-06", 3, 6)]


def test_consecutive_across_a_month_boundary():
    assert detect_runs({"2026-10-31": (2, 2), "2026-11-01": (2, 2)}) == [Run("2026-10-31", "2026-11-01", 2, 4)]


def test_thresholds_are_parameters():
    # P062 pattern is flagged if you lower the sightings bar to 3 (and only then).
    daily = {"2026-11-09": (1, 1), "2026-11-10": (1, 1), "2026-11-11": (1, 1)}
    assert detect_runs(daily, min_days=2, min_sightings=3) == [Run("2026-11-09", "2026-11-11", 3, 3)]


# ======================================================================= end to end: crawl -> API
"""
Fixture, 3 days, 2 stores (S1 Alpha, S2 Beta, both Bengaluru), 2 keywords. PF* = Peakfuel, BR* = Brawn.
(oos) = out of stock. Each product appears at most once per search.

                       D1 = Nov 1                D2 = Nov 2           D3 = Nov 3
S1 protein bar   PFX  PFW(oos) BR1         PFX(oos) BR1           PFX(oos) PFW(oos) BR1
S1 energy bar    PFX  PFW(oos) BR2         PFX(oos) BR2           PFX(oos) PFW(oos) BR2
S2 protein bar   PFY(oos) PFZ(oos) PFX     (same all 3 days)
S2 energy bar    PFZ  PFX  BR3             (same all 3 days)

Per product x store (seen, out) by day, and the verdict:
  PFX@S1  D1 (2,0)  D2 (2,2)  D3 (2,2)   -> run D2-D3, 2 days, 4 sightings -> OUTAGE, ongoing
  PFW@S1  D1 (2,2)  D2 unseen D3 (2,2)   -> unseen D2 breaks it: two 1-day runs -> no
  PFY@S2  (1,1) x 3 days                 -> 3 days but 3 sightings < 4 (the P062 case) -> no
  PFZ@S2  (2,1) x 3 days                 -> never fully out -> no
  PFX@S2  (2,0) x 3 days                 -> in stock; S1's outage doesn't leak to S2 -> no
"""
D1, D2, D3 = "2026-11-01", "2026-11-02", "2026-11-03"
STORES = [{"store_id": "S1", "name": "Alpha", "city": "Bengaluru", "lat": 1.0, "lng": 1.0},
          {"store_id": "S2", "name": "Beta", "city": "Bengaluru", "lat": 2.0, "lng": 2.0}]
KEYWORDS = {"protein bar": 3000, "energy bar": 1000}


def _serps():
    s = {}
    for kw, br in (("protein bar", "BR1"), ("energy bar", "BR2")):
        s[("S1", kw, D1)] = [row("PFX", "Peakfuel"), row("PFW", "Peakfuel", in_stock=False), row(br, "Brawn")]
        s[("S1", kw, D2)] = [row("PFX", "Peakfuel", in_stock=False), row(br, "Brawn")]
        s[("S1", kw, D3)] = [row("PFX", "Peakfuel", in_stock=False), row("PFW", "Peakfuel", in_stock=False), row(br, "Brawn")]
    for d in (D1, D2, D3):
        s[("S2", "protein bar", d)] = [row("PFY", "Peakfuel", in_stock=False), row("PFZ", "Peakfuel", in_stock=False),
                                       row("PFX", "Peakfuel")]
        s[("S2", "energy bar", d)] = [row("PFZ", "Peakfuel"), row("PFX", "Peakfuel"), row("BR3", "Brawn")]
    return s


@pytest.fixture(scope="module")
def client():
    with pytest.MonkeyPatch.context() as mp:
        import app.crawl_service.worker as W
        mp.setattr(W, "backoff", lambda a: 0)
        reset_db()
        run_crawl(FakeQuickShelf(STORES, KEYWORDS, _serps()), D1, D3)
        from app.checks_service.runner import run as run_checks
        run_checks(refetch_n=0, quiet=True)
        from app.main import app
        with TestClient(app) as c:
            yield c


def test_api_flags_exactly_the_real_outage(client):
    r = client.get("/api/stock/outages").json()
    assert (r["min_days"], r["min_sightings"], r["latest_day"]) == (2, 4, D3)
    assert len(r["outages"]) == 1, r["outages"]
    o = r["outages"][0]
    assert (o["product_id"], o["store_id"], o["store_name"]) == ("PFX", "S1", "Alpha")
    # Run D2-D3: 2 days; sightings 2 + 2 = 4; ongoing because it's still out on the latest day (D3).
    assert (o["start"], o["end"], o["days"], o["sightings"], o["ongoing"]) == (D2, D3, 2, 4, True)
    # All 4 sightings were at position 1 -> 4 first-screen appearances while unsellable.
    assert o["first_screen_hits"] == 4
    assert o["keywords"] == ["energy bar", "protein bar"]


def test_api_thresholds_can_be_overridden_per_request(client):
    # min_days=3: PFX's run is only 2 days; PFY has 3 days but 3 sightings < 4 -> nothing
    assert client.get("/api/stock/outages", params={"min_days": 3}).json()["outages"] == []
    # min_days=3, min_sightings=3: now PFY@S2 (3 days, 3 sightings) qualifies, and only it
    r = client.get("/api/stock/outages", params={"min_days": 3, "min_sightings": 3}).json()["outages"]
    assert [(o["product_id"], o["store_id"], o["days"], o["sightings"]) for o in r] == [("PFY", "S2", 3, 3)]


def test_summary_reports_the_outage_once(client):
    stock = [f for f in client.get("/api/summary").json()["findings"] if f["kind"] == "stock"]
    assert len(stock) == 1
    assert stock[0]["text"] == ("Peakfuel PFX (PFX) out of stock at Alpha (S1) since Nov 2. "
                                "It still showed on the first screen 4 times while unsellable.")
