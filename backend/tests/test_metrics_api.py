"""API tests against a tiny, hand-checkable fixture.

The fixture goes through the REAL pipeline: a fake QuickShelf serves the responses below, the real
crawler fetches + validates + stores them, the real checks run, and we query the real API.
Every expected number is worked out by hand from this table; the arithmetic is in the comments.

Keywords (monthly searches = weight):  protein bar = 3000,  oats = 1000
Stores:  S1 Alpha (Bengaluru)   S2 Beta (Bengaluru)   S3 Alpha Annex (Bengaluru, same coords as S1)
         S4 Gamma (Pune)
Brands:  PF = Peakfuel (ours), BR = Brawn, NU = Nutrova.   (sp) = sponsored, (oos) = out of stock

Day 1 = 2026-11-01
  A  S1 protein bar  total 4:  1 BR(sp)  2 PF  3 NU  4 PF(oos)
  B  S2 protein bar  total 4:  1 PF(sp)  2 BR  3 BR  4 NU
  C  S3 protein bar  identical to A
  D  S4 protein bar  total 4:  1 NU(sp)  2 NU  3 BR  4 BR
  E  S1 oats         total 2:  1 PF(sp)  2 NU
  F  S2 oats         REJECTED: response says store_id=S9 (another store's shelf, brand "Ghost")
  G  S3 oats         identical to E
  H  S4 oats         total 0   (genuinely no results in Pune)
Day 2 = 2026-11-02
  I  S1 protein bar  total 4:  1 BR(sp)  2 BR  3 PF  4 NU
  J  S2 protein bar  total 10, PARTIAL: page 1 ok, page 2 always 502
                     page 1: 1 BR(sp) 2 PF 3 BR 4 NU 5 BR(sp) 6 NU 7 BR 8 NU   | page 2: 9 PF 10 NU (never received)
  K  S3 protein bar  identical to I
  L  S4 protein bar  total 10, complete:
                     page 1: 1 BR(sp) 2 NU 3 BR 4 NU 5 BR(sp) 6 NU 7 BR 8 NU   | page 2: 9 PF 10 NU
                     (PF is at 9: OFF the first screen, so it must count as 0 of 8)
  M  S1 oats         total 2:  1 NU(sp)  2 PF
  N  S2 oats         total 2:  1 BR(sp)  2 NU
  O  S3 oats         identical to M
  P  S4 oats         total 0

Share of one search = brand slots in positions 1-8 / slots that exist in 1-8.
Across searches: weighted by monthly searches; S3 excluded (duplicate of S1); unmeasured and empty
searches excluded from the average (but counted in coverage).
"""
import pytest
from fastapi.testclient import TestClient

from tests.conftest import reset_db, run_crawl
from tests.fake_quickshelf import FakeQuickShelf, row

D1, D2 = "2026-11-01", "2026-11-02"

STORES = [
    {"store_id": "S1", "name": "Alpha", "city": "Bengaluru", "lat": 12.90, "lng": 77.60},
    {"store_id": "S2", "name": "Beta", "city": "Bengaluru", "lat": 12.95, "lng": 77.65},
    {"store_id": "S3", "name": "Alpha Annex", "city": "Bengaluru", "lat": 12.90, "lng": 77.60},
    {"store_id": "S4", "name": "Gamma", "city": "Pune", "lat": 18.50, "lng": 73.80},
]
KEYWORDS = {"protein bar": 3000, "oats": 1000}

A = [row("BR1", "Brawn", sponsored=True), row("PF1", "Peakfuel"), row("NU1", "Nutrova"), row("PF2", "Peakfuel", in_stock=False)]
B = [row("PF1", "Peakfuel", sponsored=True), row("BR1", "Brawn"), row("BR2", "Brawn"), row("NU1", "Nutrova")]
D = [row("NU1", "Nutrova", sponsored=True), row("NU2", "Nutrova"), row("BR1", "Brawn"), row("BR2", "Brawn")]
E = [row("PF3", "Peakfuel", sponsored=True), row("NU3", "Nutrova")]
I = [row("BR1", "Brawn", sponsored=True), row("BR2", "Brawn"), row("PF1", "Peakfuel"), row("NU1", "Nutrova")]
J = [row("BR1", "Brawn", sponsored=True), row("PF1", "Peakfuel"), row("BR2", "Brawn"), row("NU1", "Nutrova"),
     row("BR3", "Brawn", sponsored=True), row("NU2", "Nutrova"), row("BR4", "Brawn"), row("NU3", "Nutrova"),
     row("PF2", "Peakfuel"), row("NU4", "Nutrova")]
L = [row("BR1", "Brawn", sponsored=True), row("NU1", "Nutrova"), row("BR2", "Brawn"), row("NU2", "Nutrova"),
     row("BR3", "Brawn", sponsored=True), row("NU3", "Nutrova"), row("BR4", "Brawn"), row("NU4", "Nutrova"),
     row("PF1", "Peakfuel"), row("NU5", "Nutrova")]
M = [row("NU3", "Nutrova", sponsored=True), row("PF3", "Peakfuel")]
N = [row("BR5", "Brawn", sponsored=True), row("NU3", "Nutrova")]
GHOST = [row("GH1", "Ghost", sponsored=True), row("GH2", "Ghost")]

SERPS = {
    ("S1", "protein bar", D1): A, ("S2", "protein bar", D1): B, ("S3", "protein bar", D1): A, ("S4", "protein bar", D1): D,
    ("S1", "oats", D1): E, ("S2", "oats", D1): E, ("S3", "oats", D1): E, ("S4", "oats", D1): [],
    ("S1", "protein bar", D2): I, ("S2", "protein bar", D2): J, ("S3", "protein bar", D2): I, ("S4", "protein bar", D2): L,
    ("S1", "oats", D2): M, ("S2", "oats", D2): N, ("S3", "oats", D2): M, ("S4", "oats", D2): [],
}  # ("S2","oats",D1) is never served as-is: it's always the moved/Ghost response below.


@pytest.fixture(scope="module")
def api():
    """Crawl the fixture once with the real crawler + checks; share it across this module's tests."""
    with pytest.MonkeyPatch.context() as mp:
        import app.checks_service.checks.duplicates as dup
        import app.crawl_service.worker as W
        mp.setattr(W, "backoff", lambda a: 0)
        mp.setattr(W, "retry_after", lambda r: 0.001)
        # Fixture has 4 shared searches per store pair; production needs 20 before calling two stores the same.
        mp.setattr(dup, "ALIAS_MIN_COMPARISONS", 4)
        reset_db()
        fake = FakeQuickShelf(STORES, KEYWORDS, SERPS)
        fake.always(("S2", "oats", D1, 1), FakeQuickShelf.moved("S9", GHOST))
        fake.always(("S2", "protein bar", D2, 2), FakeQuickShelf.status(502))
        result = run_crawl(fake, D1, D2)
        from app.checks_service.runner import run as run_checks
        checks = run_checks(refetch_n=0, quiet=True)
        from app.main import app
        with TestClient(app) as c:
            yield {"client": c, "fake": fake, "crawl": result, "checks": checks}


def get(api, path, **params):
    r = api["client"].get(path, params=params)
    assert r.status_code == 200, r.text
    return r.json()


# ======================================================================= the core number

def test_overall_share_day1_weighted_split_and_excludes_duplicate(api):
    p = get(api, "/api/visibility/trend")["points"]
    d1 = p[0]["share"]
    assert p[0]["day"] == D1
    # Usable day-1 searches (canonical stores, measured, non-empty): A, B, D (protein bar, w=3000) and E (oats, w=1000).
    #   W = 3*3000 + 1000 = 10000
    # organic:   A has PF at 2 and 4 -> 2/4 * 3000 = 1500                    -> 1500 / 10000 = 0.15
    # sponsored: B has PF(sp) at 1 -> 1/4 * 3000 = 750; E PF(sp) 1/2 * 1000 = 500 -> 1250 / 10000 = 0.125
    # total = 0.15 + 0.125 = 0.275
    assert d1["state"] == "ok"
    assert d1["organic"] == pytest.approx(0.15)
    assert d1["sponsored"] == pytest.approx(0.125)
    assert d1["total"] == pytest.approx(0.275)
    # in_stock: A's PF2 is oos, so A contributes 1/4*3000 = 750; B 750; E 500 -> 2000 / 10000 = 0.2
    assert d1["in_stock"] == pytest.approx(0.2)
    # If S3 (duplicate of S1) were counted, C and G would add: W += 3000+1000 -> 14000,
    # organic += 1500 -> 3000, sponsored += 500 -> 1750, total = 4750/14000 = 0.339. We must NOT see that.
    assert d1["total"] != pytest.approx(4750 / 14000)


def test_overall_share_day2(api):
    d2 = get(api, "/api/visibility/trend")["points"][1]["share"]
    # Usable day-2 searches: I, J, L (protein bar, 3000 each) and M, N (oats, 1000 each). P is empty.
    #   W = 3*3000 + 2*1000 = 11000
    # organic: I PF at 3 -> 1/4*3000 = 750; J PF at 2 -> 1/8*3000 = 375; L PF at 9 -> 0 (off screen);
    #          M PF at 2 -> 1/2*1000 = 500                                       -> 1625
    # sponsored: none.  total = 1625 / 11000 = 0.14773 -> rounded to 4 dp = 0.1477
    # (If position 9 wrongly counted, L would add 1/10*3000 = 300 -> 1925/11000 = 0.175.)
    assert d2["organic"] == pytest.approx(0.1477)
    assert d2["sponsored"] == 0
    assert d2["total"] == pytest.approx(0.1477)


def test_rank_beyond_first_screen_counts_as_zero(api):
    """L: S4 protein bar day 2 has PF only at position 9, on page 2 (crawled fine). First-screen share = 0/8."""
    serp = get(api, "/api/serp", store_id="S4", keyword="protein bar", day=D2)
    assert serp["status"] == "complete" and len(serp["results"]) == 10
    assert next(r for r in serp["results"] if r["brand"] == "Peakfuel")["position"] == 9
    s = get(api, "/api/visibility/trend", keyword="protein bar", store_id="S4")["points"][1]["share"]
    assert s["state"] == "ok" and s["total"] == 0


def test_coverage_counts_unmeasured_and_empty_honestly(api):
    p = get(api, "/api/visibility/trend")["points"]
    c1, c2 = p[0]["share"]["coverage"], p[1]["share"]["coverage"]
    # Day 1, canonical stores S1,S2,S4 x 2 keywords = 6 searches. F (rejected) not measured -> 5 measured.
    # H is measured-and-empty. Weight measured = (3*3000 + 2*1000) / (3*3000 + 3*1000) = 11000/12000
    assert (c1["searches_expected"], c1["searches_measured"], c1["searches_empty"]) == (6, 5, 1)
    assert c1["weight_measured_pct"] == pytest.approx(11000 / 12000)
    # Day 2: all 6 measured; J is partial; P is empty.
    assert (c2["searches_expected"], c2["searches_measured"], c2["searches_partial"], c2["searches_empty"]) == (6, 6, 1, 1)


# ======================================================================= required edge cases

def test_keyword_with_zero_results_in_a_city_is_no_results_not_zero_percent(api):
    """oats in Pune returned total=0 on both days: there is no shelf, so 'no results', never 0%."""
    pts = get(api, "/api/visibility/trend", keyword="oats", city="Pune")["points"]
    assert [p["day"] for p in pts] == [D1, D2]
    for p in pts:
        s = p["share"]
        # S4 is the only Pune store; its oats search was measured (1 of 1) and was empty.
        assert s["state"] == "no_results"
        assert s["total"] is None and s["organic"] is None and s["sponsored"] is None
        assert (s["coverage"]["searches_measured"], s["coverage"]["searches_empty"]) == (1, 1)
    serp = get(api, "/api/serp", store_id="S4", keyword="oats", day=D1)
    assert serp["status"] == "empty" and serp["total"] == 0 and serp["results"] == []


def test_partial_serp_is_flagged_and_share_uses_first_screen_only(api):
    """J: page 1 ok, page 2 failed. Positions 1-8 (the first screen) are complete, so first-screen
    share is computed over the 8 slots page 1 provides; it is NOT computed over total=10, and
    positions 9-10 (where PF also sits at 9) are reported as not measured rather than guessed."""
    serp = get(api, "/api/serp", store_id="S2", keyword="protein bar", day=D2)
    assert serp["status"] == "partial"
    assert serp["total"] == 10
    assert [r["position"] for r in serp["results"]] == list(range(1, 9))    # 9, 10 never stored

    s = get(api, "/api/visibility/trend", keyword="protein bar", store_id="S2")["points"][1]["share"]
    # J page 1: PF only at position 2 -> 1 of 8 first-screen slots = 0.125.
    # (If we wrongly used all 10 results we'd get 2/10 = 0.2; if we divided by total we'd get 1/10 = 0.1.)
    assert s["total"] == pytest.approx(1 / 8)
    assert s["coverage"]["searches_partial"] == 1

    checks = get(api, "/api/quality")["checks"]
    flagged = [c for c in checks if c["scope"] == "store=S2 day=%s" % D2]
    assert len(flagged) == 1 and flagged[0]["status"] == "warn"
    assert "positions 1-8 measured, 9-24 NOT measured" in flagged[0]["detail"]
    day2 = next(d for d in get(api, "/api/quality")["coverage_by_day"] if d["day"] == D2)
    assert day2["partial"] == 1


def test_store_mismatch_response_is_rejected_and_in_no_metric(api):
    """F asked for S2 but the platform answered with S9's shelf (brand 'Ghost'). It must be
    rejected: no rows stored, the search counts as not measured, and 'Ghost' appears nowhere."""
    fake = api["fake"]
    # The crawler retried it (it could be transient), then gave up: 1 round = 4 calls. Bad data gets no second round.
    assert fake.attempts(("S2", "oats", D1, 1)) == 4

    serp = get(api, "/api/serp", store_id="S2", keyword="oats", day=D1)
    assert serp["status"] == "failed" and serp["results"] == []

    s = get(api, "/api/visibility/trend", keyword="oats", store_id="S2")["points"]
    assert s[0]["share"]["state"] == "not_measured" and s[0]["share"]["total"] is None
    # Day 2 (N) is real: PF absent -> 0 of 2 slots = 0.0, a measured zero.
    assert s[1]["share"]["state"] == "ok" and s[1]["share"]["total"] == 0

    assert "Ghost" not in get(api, "/api/meta")["brands"]
    comp = get(api, "/api/competitors", keyword="oats", current_days=1)
    assert "Ghost" not in [b["brand"] for b in comp["brands"]]
    identity = [c for c in get(api, "/api/quality")["checks"] if c["check_name"] == "response_identity"]
    assert len(identity) == 1 and identity[0]["status"] == "fail" and "store_id" in identity[0]["detail"]


def test_duplicate_store__identical_page1_in_at_least_98pct_of_at_least_N_shared_searches(api):
    """Rule: store B is a duplicate of store A if, over the searches both have measured
    (at least ALIAS_MIN_COMPARISONS = N of them; 20 in production, 4 here), page 1 is identical
    (same positions, products, prices, stock, sponsored flags) in >= 98% of them.
    The lower store id is kept. S3 matches S1 in 4/4; S2 differs from S1 in every search."""
    meta = get(api, "/api/meta")
    assert meta["duplicate_stores"] == [{"store_id": "S3", "counted_as": "S1"}]
    assert [s["store_id"] for s in meta["stores"]] == ["S1", "S2", "S4"]
    r = api["client"].get("/api/serp", params={"store_id": "S3", "keyword": "oats", "day": D1})
    assert r.status_code == 422 and "duplicate of S1" in r.json()["detail"]


def test_duplicate_store__not_declared_with_fewer_than_N_shared_searches(api):
    """Same rule, other side: S3 is identical to S1, but in only 4 shared searches. At the
    production threshold (N = 20) that's too little evidence, so nothing is declared a duplicate."""
    from app.checks_service.checks import coverage as cov_mod
    from app.checks_service.checks.duplicates import find_duplicates
    from app.checks_service.loader import load
    from app.checks_service.report import Report
    jobs, _, rows = load()
    cov = {k: v for k, v in cov_mod.build_coverage(jobs, Report(quiet=True)).items()}
    assert find_duplicates(rows, cov, min_comparisons=20) == []
    # ...and at N = 4 the same data gives exactly S3 -> S1, identical in 4 of 4.
    assert find_duplicates(rows, cov, min_comparisons=4) == [("S3", "S1", 4, 4)]
    # S2 vs S1 share 3 measured searches (F is rejected), none identical: never a duplicate.
    assert all(d[0] != "S2" for d in find_duplicates(rows, cov, min_comparisons=1))


# ======================================================================= breakdown / competitors / summary

def test_breakdown_by_keyword_day2_vs_day1(api):
    b = get(api, "/api/visibility/breakdown", by="keyword", current_days=1)
    assert b["current"] == {"start": D2, "end": D2} and b["baseline"] == {"start": D1, "end": D1}
    rows = {r["group"]: r for r in b["rows"]}
    pb, oats = rows["protein bar"], rows["oats"]
    # protein bar day 1: A, B, D, W = 9000. organic 1500 -> 0.1667; sponsored 750 -> 0.0833; total 0.25
    assert pb["baseline"]["total"] == pytest.approx(0.25)
    # protein bar day 2: I, J, L, W = 9000. organic 750 + 375 = 1125 -> 0.125; sponsored 0; total 0.125
    assert pb["current"]["total"] == pytest.approx(0.125)
    # delta = 0.125 - 0.25 = -0.125; organic 0.125 - 0.1667 = -0.0417; sponsored 0 - 0.0833 = -0.0833
    assert pb["delta"] == pytest.approx({"total": -0.125, "organic": -0.0417, "sponsored": -0.0833})
    # oats day 1: only E usable (F unmeasured, H empty): PF(sp) 1/2 -> 0.5
    # oats day 2: M (PF 1/2) and N (0/2), each w=1000 -> (500 + 0) / 2000 = 0.25 ; delta -0.25
    assert oats["baseline"]["total"] == pytest.approx(0.5)
    assert oats["current"]["total"] == pytest.approx(0.25)
    # Ordered by delta x monthly searches: protein bar -0.125*3000 = -375 before oats -0.25*1000 = -250
    assert [r["group"] for r in b["rows"]] == ["protein bar", "oats"]
    # Who gained on protein bar? Brawn day 1: A sp 1/4, B org 2/4, D org 2/4 -> (750+1500+1500)/9000 = 0.4167
    # Brawn day 2: I sp1+org1 of 4 (1500), J sp2+org2 of 8 (1500), L sp2+org2 of 8 (1500) -> 4500/9000 = 0.5
    # Nutrova: day 1 (750+750+1500)/9000 = 0.3333, day 2 I 750 + J 3/8*3000=1125 + L 4/8*3000=1500 = 3375/9000 = 0.375
    # Brawn +0.0833 > Nutrova +0.0417 -> top gainer Brawn
    assert pb["top_gainer"] == "Brawn"


def test_competitors_protein_bar(api):
    c = get(api, "/api/competitors", keyword="protein bar", current_days=1)
    br = {b["brand"]: b for b in c["brands"]}
    # Hand numbers from the breakdown test above.
    assert br["Brawn"]["baseline"]["total"] == pytest.approx(0.4167)
    assert br["Brawn"]["current"]["total"] == pytest.approx(0.5)
    assert br["Nutrova"]["current"]["total"] == pytest.approx(0.375)
    assert br["Peakfuel"]["current"]["total"] == pytest.approx(0.125)
    # Sorted by gain: Brawn +0.0833, Nutrova +0.0417, Peakfuel -0.125
    assert [b["brand"] for b in c["brands"]] == ["Brawn", "Nutrova", "Peakfuel"]
    # Shares of the first screen across all brands sum to 1 on a day with no empty slots:
    # day 2 protein bar: 0.5 + 0.375 + 0.125 = 1.0
    assert sum(b["current"]["total"] for b in c["brands"]) == pytest.approx(1.0)


def test_summary_big_move_without_history_is_watch_not_a_trend(api):
    """2 days of data: day 2 is 13 pts below day 1, but a sustained change needs >= 3 days before it
    (change_point min_before). So no loss is claimed; the headline reports the move as 'watch'."""
    s = get(api, "/api/summary")
    # Latest day = day 2: total 0.1477 (see test_overall_share_day2). No sustained drop -> baseline is
    # the prior days available: only day 1 -> 0.275. Delta = 0.1477 - 0.275 = -0.1273 -> "-13 pts".
    assert s["day"] == D2
    assert s["yesterday"]["total"] == pytest.approx(0.1477)
    assert s["baseline"]["total"] == pytest.approx(0.275)
    assert s["delta"]["total"] == pytest.approx(-0.1273)
    assert s["baseline_label"] == "the prior day (Nov 1)"
    assert s["headline_kind"] == "watch"
    assert s["headline"] == ("Peakfuel held 15% of first-screen slots (top 8) on Nov 2, -13 pts vs the prior day (Nov 1). "
                             "Not a sustained change yet.")
    assert s["data_verdict"] == "trusted_with_gaps"
    assert get(api, "/api/losses")["losses"] == []


def test_no_results_pair_is_not_counted_as_stable(api):
    """4 keyword x city pairs. oats x Pune returned total=0 every day (H, P): that's 'no results', not 'stable'.
    The other 3 (protein bar x Bengaluru, protein bar x Pune, oats x Bengaluru) have results and, with only
    2 days, no sustained drop -> 3 stable."""
    lo = get(api, "/api/losses")
    assert lo["no_results_pairs"] == [{"keyword": "oats", "city": "Pune"}]
    assert lo["stable_pairs"] == 3


def test_data_notes_are_plain_words(api):
    q = get(api, "/api/quality")
    # Canonical stores: S1, S2, S4 (S3 is a duplicate of S1) -> 3.
    assert q["stores_total"] == 3
    notes = [(n["kind"], n["text"]) for n in q["notes"]]
    assert notes == [
        # Day 1: F (S2 oats) was rejected -> 1 store, 1 search not measured.
        ("missing", "Nov 1: at 1 of 3 stores, 1 search wasn't measured. It's left out of every number, not counted as zero."),
        # Day 2: J (S2 protein bar) is page-1 only.
        ("partial", "Nov 2: at 1 of 3 stores only the top 8 were collected. Share numbers aren't affected (they only "
                    "use the top 8). Out-of-stock checks use lower positions too, so an outage around this day could "
                    "be missed or wrong."),
        ("duplicate", "Alpha Annex (S3) shows exactly the same results as Alpha (S1), so it's the same store: counted once."),
        ("not_available", "Not available from the platform: units in stock (only in/out), sales and ad spend."),
    ]
    assert [n["short"] for n in q["notes"] if n["short"]] == [
        "Nov 1: 1 search not measured at 1 of 3 stores", "Nov 2: top 8 only at 1 of 3 stores"]
    for _, text in notes:                     # no log-speak on the page
        for raw in ("store=", "http_", "5xx", "day=20"):
            assert raw not in text


# ======================================================================= validation

@pytest.mark.parametrize("path,params,needle", [
    ("/api/visibility/trend", {"keyword": "protien bar"}, "unknown keyword"),
    ("/api/visibility/trend", {"city": "Mumbai"}, "unknown city"),
    ("/api/visibility/trend", {"start": "2026-11-05"}, "outside the data"),
    ("/api/visibility/trend", {"start": D2, "end": D1}, "after end"),
    ("/api/stock/outages", {"brand": "Nike"}, "unknown brand"),
    ("/api/visibility/breakdown", {"current_days": 7}, "has no data"),          # baseline would be before Nov 1
    ("/api/serp", {"store_id": "S99", "keyword": "oats", "day": D1}, "unknown store"),
    ("/api/serp", {"store_id": "S1", "keyword": "oats", "day": "yesterday"}, "pattern"),
])
def test_bad_input_is_an_error_not_an_empty_result(api, path, params, needle):
    r = api["client"].get(path, params=params)
    assert r.status_code == 422
    assert needle in r.text
