# Netr take-home: Peakfuel shelf monitor

> Work in progress. Sections below are final; the rest of the README (how to run, choices, scaling,
> where I disagreed with the AI) is still to come.

## The metric: first-screen share (top 8)

Every share number in the API and on the page is **first-screen share (top 8)**: the share of the
slots in positions 1-8 held by the brand, averaged across searches weighted by monthly search volume.
Positions 9+ are not counted. It is split into **organic + sponsored = total**, so owned and rented
visibility are never blended. The label and definition come from `/api/meta` (`metric_name`,
`metric_definition`) so the page can't drift from the backend.

A value is `null` with `state: "not_measured"` when nothing was measured, and `null` with
`state: "no_results"` when the platform genuinely returned 0 results. It is never shown as 0%.
A search where only page 1 was collected is `partial`, and that is fine for this metric: page 1 is
the whole first screen.

## Outage rule

A Peakfuel product is reported **out of stock at a store** when:

1. **Unit = one product at one store.** Stock is per dark store, so a one-store outage is real and
   actionable; there is no minimum number of stores. Multi-store outages are grouped in the summary.
2. **A day counts as "out" only if every sighting that day said out of stock.** A product is seen once
   per search it appears in; in this data two searches on the same day can disagree.
3. **A day with no sightings breaks the streak.** Not seen means not measured, not out of stock.
4. **Outage = ≥ 2 consecutive out days AND ≥ 4 out-of-stock sightings across them.**

Thresholds live in `backend/app/config/thresholds.py` (`OUTAGE_MIN_DAYS`, `OUTAGE_MIN_SIGHTINGS`) and
can be overridden per request: `/api/stock/outages?min_days=&min_sightings=`.

### Why these thresholds

Any product shows out of stock on ~8% of sightings at random. A rule that only counts days
raises many false alarms: Peakfuel has 484 product-store pairs, so three random out days in a row
happen somewhere in most crawls (that's how P062 at S05 looked like an outage). Requiring 4 out
sightings means the chance from noise is about 0.08⁴ ≈ 4 in 100,000 per window.

Between "≥ 3 days & ≥ 4 sightings" and "≥ 2 days & ≥ 4 sightings" we chose the faster one: missing a
real outage for a day costs more than one extra false alarm, so flagging P001 on Nov 12 instead of
Nov 13 is worth going from ~0.12 to ~0.16 false outages per 14-day crawl.

Regenerate this with `cd backend && python scripts/outage_sim.py` (seeded, about 8 s):

- out-of-stock rate per sighting, outside detected outages: **0.0799** (2885 of 36092 sightings, 6 brands)
- independence check, 6859 product-store-days seen twice:
  observed 0 / 1 / 2 out = 5785 / 1027 / 47; expected if independent = 5806 / 1009 / 44
- Peakfuel exposure: 484 product-store pairs over 14 days; seen 1x on 4550 days, 2x on 1724 days

| Rule (2000 simulated noise-only crawls, seed 1) | False outages per crawl | Ongoing outages on Nov 14, first flagged |
|---|---|---|
| ≥ 2 days | 22.65 | P001@S04 Nov 12, P001@S05 Nov 12, P021@S11 Nov 14, P103@S04 Nov 14 |
| **≥ 2 days & ≥ 4 sightings (production)** | **0.16** | P001@S04 Nov 12, P001@S05 Nov 12 |
| ≥ 3 days | 1.61 | P001@S04 Nov 13, P001@S05 Nov 13 |
| ≥ 3 days & ≥ 4 sightings | 0.12 | P001@S04 Nov 13, P001@S05 Nov 13 |
| ≥ 4 days | 0.11 | P001@S04 Nov 14, P001@S05 Nov 14 |

### The assumption behind it, and when it breaks

The simulation treats every sighting as independent noise. **That holds in this mock:**
`quickshelf_mock.py` seeds a separate RNG per (store, keyword, day) and draws stock once per row, so
the same product in two searches on the same day gets two independent draws (re-fetching the *same*
search returns the same draw). The data agrees: the observed 0/1/2-out split above matches the
independent expectation (χ² ≈ 0.6).

**On a real platform it would not hold.** Stock belongs to the product at the store, so two searches
on the same day would almost always agree, and "4 sightings" would overstate the evidence (two
same-day sightings are close to one observation). Real noise also looks different: mostly short real
outages, not coin flips. On real data I'd count distinct out days rather than sightings, and re-fit the
threshold on labelled history (for example, outages confirmed by the brand's own inventory feed).
