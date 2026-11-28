#!/usr/bin/env python3
"""Regenerate the README "Outage rule" table: how many false outages does each candidate rule
raise on pure noise, and how soon does it flag the real ones?

    cd backend && python scripts/outage_sim.py                    # uses data/quickshelf.db
    python scripts/outage_sim.py --db path/to.db --runs 5000 --seed 7

Method
  1. Noise rate p = out-of-stock share of all sightings (canonical stores, all brands), EXCLUDING
     sightings inside outages the production rule detects (those are real, not noise).
  2. Independence check: on product-store-days seen exactly twice (outside real outages), compare
     how often 0/1/2 sightings are out against Binomial(2, p). The simulation assumes independence,
     so this must hold for its numbers to mean anything.
  3. Exposure: the brand's REAL sighting pattern, i.e. how many times each product was seen at
     each store on each day. Noise is simulated on exactly that pattern.
  4. For each rule, run `--runs` simulated crawls of pure noise through the SAME detect_runs() the
     API uses, and report false outages per crawl. Then apply each rule to the real data and
     report when it first flags each outage that is ongoing on the latest day.
"""
import argparse
import os
import random
import sys
from collections import defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--db", default=str(BACKEND / "data" / "quickshelf.db"))
ap.add_argument("--brand", default="Peakfuel")
ap.add_argument("--runs", type=int, default=2000)
ap.add_argument("--seed", type=int, default=1)
args = ap.parse_args()
os.environ["DB_PATH"] = args.db  # must be set before app.config.db is imported

from app.config.thresholds import OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS  # noqa: E402
from app.metrics_service import repos as R  # noqa: E402
from app.metrics_service.services.common import nice_day  # noqa: E402
from app.metrics_service.services.stock import detect_runs  # noqa: E402

PRODUCTION = (OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS)
RULES = sorted({(2, 0), (3, 0), (3, 4), (4, 0), (2, 4), PRODUCTION})


def series_by_pair(brand):
    """(product, store) -> {day: (seen, oos)}"""
    out = defaultdict(dict)
    for r in R.product_stock(brand):
        out[(r["product_id"], r["store_id"])][r["day"]] = (r["seen"], r["oos"])
    return out


def main():
    brands = R.brands()
    all_series = {b: series_by_pair(b) for b in brands}

    # 1. real outages (production rule) are excluded from the noise estimate
    real_days = set()
    for b, pairs in all_series.items():
        for k, s in pairs.items():
            for run in detect_runs(s, *PRODUCTION):
                real_days.update((b, k, d) for d in s if run.start <= d <= run.end)
    seen = oos = 0
    two = [0, 0, 0]  # product-store-days seen exactly twice: how many had 0 / 1 / 2 sightings out
    for b, pairs in all_series.items():
        for k, s in pairs.items():
            for d, (n, o) in s.items():
                if (b, k, d) in real_days:
                    continue
                seen += n
                oos += o
                if n == 2:
                    two[o] += 1
    p = oos / seen
    print("## Noise\n")
    print("- out-of-stock rate per sighting, outside detected outages: **%.4f** (%d of %d sightings, %d brands)"
          % (p, oos, seen, len(brands)))
    n2 = sum(two)
    exp = [n2 * (1 - p) ** 2, n2 * 2 * p * (1 - p), n2 * p * p]
    print("- independence check, %d product-store-days seen twice:" % n2)
    print("  - observed 0 / 1 / 2 out: %d / %d / %d" % tuple(two))
    print("  - expected if independent: %.0f / %.0f / %.0f" % tuple(exp))

    # 3. exposure
    pairs = all_series[args.brand]
    days = sorted({d for s in pairs.values() for d in s})
    dist = defaultdict(int)
    for s in pairs.values():
        for n, _ in s.values():
            dist[n] += 1
    print("- %s exposure: %d product-store pairs over %d days; sightings per day: %s\n"
          % (args.brand, len(pairs), len(days), ", ".join("%dx: %d" % kv for kv in sorted(dist.items()))))

    # 4a. false outages on pure noise
    rng = random.Random(args.seed)
    false = defaultdict(int)
    for _ in range(args.runs):
        for s in pairs.values():
            sim = {d: (n, sum(rng.random() < p for _ in range(n))) for d, (n, _) in s.items()}
            if not any(o == n for n, o in sim.values()):
                continue  # no fully-out day: no rule can fire
            for rule in RULES:
                false[rule] += len(detect_runs(sim, *rule))

    # 4b. when does each rule first flag the outages ongoing on the latest day (real data)?
    def first_flag(s, rule):
        for d in days:
            prefix = {x: v for x, v in s.items() if x <= d}
            if any(run.end == d for run in detect_runs(prefix, *rule)):
                return d
        return None

    print("## Rules (%d simulated noise-only crawls, seed %d)\n" % (args.runs, args.seed))
    print("| Rule | False outages per crawl | Ongoing outages on %s, first flagged |" % nice_day(days[-1]))
    print("|---|---|---|")
    for rule in RULES:
        flagged = []
        for k, s in sorted(pairs.items()):
            runs = detect_runs(s, *rule)
            if runs and runs[-1].end == days[-1]:
                flagged.append("%s@%s %s" % (k[0], k[1], nice_day(first_flag(s, rule))))
        name = ">=%d days" % rule[0] + (" & >=%d sightings" % rule[1] if rule[1] else "")
        if rule == PRODUCTION:
            name = "**%s (production)**" % name
        print("| %s | %.2f | %s |" % (name, false[rule] / args.runs, ", ".join(flagged) or "none"))


if __name__ == "__main__":
    main()
