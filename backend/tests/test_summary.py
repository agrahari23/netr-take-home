"""Morning summary + 'where we lost ground', against a hand-checkable 6-day fixture.

Keywords: protein bar = 3000, oats = 2000 monthly searches.
Stores:   S1 Alpha (Bengaluru), S2 Beta (Bengaluru), S3 Gamma (Pune).
Days:     D1..D6 = Nov 1..6.  PF = Peakfuel, BR = Brawn, NU = Nutrova; (sp) sponsored, (oos) out of stock.

protein bar  S1, S2   D1-D3: 1 NU(sp)  2 PFA  3 PFB  4 BR1          -> PF organic 2/4 = 0.50
                      D4-D6: 1 BR1(sp) 2 BR2  3 PFA  4 NU1          -> PF organic 1/4 = 0.25
                      (at S1, PFA is OUT OF STOCK on D4-D6)
protein bar  S3       all days: 1 NU1(sp) 2 NU2 3 BR1 4 BR2         -> PF 0
oats         S1,S2,S3 all days: 1 PFA(sp) 2 NU3                     -> PF sponsored 1/2 = 0.50
                      (at S1, PFA is OUT OF STOCK on D4-D6)

So: one sustained drop, protein bar in Bengaluru from D4; one outage, PFA at S1 from D4
(seen twice a day: protein bar + oats; 3 days x 2 = 6 out sightings >= 4).
"""
import pytest
from fastapi.testclient import TestClient

from tests.conftest import reset_db, run_crawl
from tests.fake_quickshelf import FakeQuickShelf, row

DAYS = ["2026-11-0%d" % i for i in range(1, 7)]
STORES = [{"store_id": "S1", "name": "Alpha", "city": "Bengaluru", "lat": 1.0, "lng": 1.0},
          {"store_id": "S2", "name": "Beta", "city": "Bengaluru", "lat": 2.0, "lng": 2.0},
          {"store_id": "S3", "name": "Gamma", "city": "Pune", "lat": 3.0, "lng": 3.0}]
KEYWORDS = {"protein bar": 3000, "oats": 2000}


def _serps():
    s = {}
    for i, d in enumerate(DAYS):
        after = i >= 3
        for st in ("S1", "S2"):
            oos = after and st == "S1"
            s[(st, "protein bar", d)] = (
                [row("BR1", "Brawn", sponsored=True), row("BR2", "Brawn"), row("PFA", "Peakfuel", in_stock=not oos),
                 row("NU1", "Nutrova")] if after else
                [row("NU1", "Nutrova", sponsored=True), row("PFA", "Peakfuel"), row("PFB", "Peakfuel"), row("BR1", "Brawn")])
            s[(st, "oats", d)] = [row("PFA", "Peakfuel", sponsored=True, in_stock=not oos), row("NU3", "Nutrova")]
        s[("S3", "protein bar", d)] = [row("NU1", "Nutrova", sponsored=True), row("NU2", "Nutrova"),
                                       row("BR1", "Brawn"), row("BR2", "Brawn")]
        s[("S3", "oats", d)] = [row("PFA", "Peakfuel", sponsored=True), row("NU3", "Nutrova")]
    return s


@pytest.fixture(scope="module")
def client():
    with pytest.MonkeyPatch.context() as mp:
        import app.crawl_service.worker as W
        mp.setattr(W, "backoff", lambda a: 0)
        reset_db()
        run_crawl(FakeQuickShelf(STORES, KEYWORDS, _serps()), DAYS[0], DAYS[-1])
        from app.checks_service.runner import run as run_checks
        run_checks(refetch_n=0, quiet=True)
        from app.main import app
        with TestClient(app) as c:
            yield c


# ======================================================================= where we lost ground

def test_losses_finds_the_one_sustained_drop_per_keyword_x_city(client):
    lo = client.get("/api/losses").json()
    # 4 keyword x city pairs; only protein bar x Bengaluru changed -> 1 loss, 3 stable.
    assert lo["stable_pairs"] == 3
    assert len(lo["losses"]) == 1
    l = lo["losses"][0]
    assert (l["keyword"], l["city"], l["monthly_searches"], l["since"]) == ("protein bar", "Bengaluru", 3000, "2026-11-04")
    # Daily series 0.50, 0.50, 0.50, 0.25, 0.25, 0.25 -> change point at D4.
    # Before window = up to 7 days before D4, clipped to the data = D1-D3. Since window = D4-D6.
    assert l["before_window"] == {"start": "2026-11-01", "end": "2026-11-03"}
    assert l["since_window"] == {"start": "2026-11-04", "end": "2026-11-06"}
    # PF before: organic 2/4 = 0.50 at S1 and S2 (same weight) -> 0.50; since: organic 1/4 -> 0.25
    assert (l["before"]["total"], l["before"]["organic"], l["before"]["sponsored"]) == (0.5, 0.5, 0)
    assert (l["since_share"]["total"], l["since_share"]["organic"]) == (0.25, 0.25)
    assert l["delta"] == {"total": -0.25, "organic": -0.25, "sponsored": 0}


def test_loss_gainer_is_reported_as_share_not_spend(client):
    g = client.get("/api/losses").json()["losses"][0]["gainer"]
    # Brawn before: BR1 organic at 4 -> 1/4 = 0.25. Since: BR1(sp) at 1 + BR2 at 2 -> sponsored 0.25, organic 0.25 = 0.50.
    # Delta +0.25, all of it sponsored. (Nutrova: sponsored 0.25 -> organic 0.25 = +0, so Brawn is the top gainer.)
    assert g["brand"] == "Brawn"
    assert g["delta"] == {"total": 0.25, "organic": 0, "sponsored": 0.25}


def test_loss_carries_our_stock_outage_and_store_detail(client):
    l = client.get("/api/losses").json()["losses"][0]
    # PFA at S1: out on D4, D5, D6 in both protein bar and oats -> 3 days, 6 out sightings -> outage, ongoing.
    assert [(h["product_id"], h["store_id"], h["store_name"], h["out_since"]) for h in l["stock"]] == \
        [("PFA", "S1", "Alpha", "2026-11-04")]
    # Per store: both 0.50 -> 0.25 (stock doesn't change rank here); S1 carries the outage flag.
    assert [(s["store_id"], s["before"]["total"], s["since"]["total"], s["out_of_stock"]) for s in l["stores"]] == \
        [("S1", 0.5, 0.25, ["PFA"]), ("S2", 0.5, 0.25, [])]


# ======================================================================= the summary

def test_headline_leads_with_the_problem_and_claims_only_what_data_shows(client):
    s = client.get("/api/summary").json()
    assert s["headline_kind"] == "problem"
    assert s["headline"] == (
        "Protein bar in Bengaluru fell from 50% to 25% of first-screen slots (top 8) since Nov 4. "
        "Brawn's share rose 25 pts (sponsored +25 pts, organic +0 pts). "
        "Your Peakfuel PFA is out of stock at Alpha (S1).")
    for word in ("bought", "paid", "spent", "budget"):
        assert word not in s["headline"].lower()


def test_tile_baseline_is_before_the_drop_not_the_prior_7_days(client):
    s = client.get("/api/summary").json()
    # Latest day D6: protein bar S1 .25, S2 .25, S3 0 (w 3000 each); oats PF(sp) .5 at all 3 (w 2000 each).
    #   W = 3*3000 + 3*2000 = 15000. organic = 3000*.25*2 = 1500 -> 0.10; sponsored = 2000*.5*3 = 3000 -> 0.20
    #   total = 4500/15000 = 0.30
    assert (s["yesterday"]["total"], s["yesterday"]["organic"], s["yesterday"]["sponsored"]) == (0.3, 0.1, 0.2)
    # Baseline = D1-D3 (before the D4 drop): protein bar S1, S2 .5 -> 3000; oats 3000 -> 6000/15000 = 0.40
    assert s["baseline_window"] == {"start": "2026-11-01", "end": "2026-11-03"}
    assert s["baseline"]["total"] == 0.4
    assert s["baseline_label"] == "Nov 1-3, before the Nov 4 drop"
    # Delta -0.10 (all organic). The naive prior-days baseline D1-D5 would be (3*0.40 + 2*0.30)/5 = 0.36,
    # i.e. -0.06: it would hide 40% of the drop.
    assert s["delta"] == {"total": -0.1, "organic": -0.1, "sponsored": 0}
    assert s["baseline"]["total"] != pytest.approx(0.36)


def test_sellable_share_drops_with_the_outage(client):
    s = client.get("/api/summary").json()
    # D6 in-stock PF slots: S1 protein bar PFA oos -> 0; S2 protein bar 1/4*3000 = 750;
    # oats S1 PFA oos -> 0; S2 and S3 1/2*2000 = 1000 each -> 2750 / 15000 = 0.18333 -> 0.1833
    assert s["yesterday"]["in_stock"] == pytest.approx(0.1833)


def test_findings_list_loss_then_stock(client):
    f = client.get("/api/summary").json()["findings"]
    assert [x["kind"] for x in f] == ["loss", "stock"]
    # PFA's 6 out sightings were all on the first screen (positions 3 and 1).
    assert f[1]["text"] == ("Peakfuel PFA (PFA) out of stock at Alpha (S1) since Nov 4. "
                            "It still showed on the first screen 6 times while unsellable.")
