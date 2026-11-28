"""Every analysis threshold, in one place. Change a number here and the API, checks, tests and
scripts/outage_sim.py all follow. Each value says why it is what it is.
"""

# ---------------------------------------------------------------- the metric
FIRST_SCREEN = 8                # positions 1-8 = the first screen; the metric is "first-screen share (top 8)"
METRIC_NAME = "First-screen share (top 8)"
METRIC_DEFINITION = ("Share of the slots in positions 1-8 held by the brand, averaged across searches "
                     "weighted by monthly search volume. Positions 9+ are not counted.")

# ---------------------------------------------------------------- stock outages
# A product at a store is "out" on a day only if EVERY sighting that day said out of stock.
# An outage = >= OUTAGE_MIN_DAYS consecutive out days AND >= OUTAGE_MIN_SIGHTINGS out sightings.
# Agreed rule: missing a real outage for a day costs more than one extra false alarm, so we take
# the faster rule (P001 flagged on its 2nd day) at ~0.16 false outages per 14-day crawl vs ~0.12.
# Numbers: scripts/outage_sim.py (README, "Outage rule").
OUTAGE_MIN_DAYS = 2
OUTAGE_MIN_SIGHTINGS = 4        # chance from 8% noise ~ 0.08^4 = 4e-5 per window

# ---------------------------------------------------------------- change detection ("since when")
CHANGE_MIN_ABS = 0.05           # a shift must be >= 5 percentage points of first-screen share
CHANGE_MIN_SIGMA = 2.0          # ...and >= 2x the day-to-day noise before it
FINDING_MIN_DROP = 0.05         # summary reports drops of >= 5 pts
HIGH_VOLUME_KEYWORD = 20000     # monthly searches at which a loss is 'high' severity

# ---------------------------------------------------------------- duplicate stores
ALIAS_MIN_COMPARISONS = 20      # shared measured searches needed before calling two stores the same
ALIAS_MIN_IDENTICAL = 0.98      # ...and the share of them whose page 1 must be identical
