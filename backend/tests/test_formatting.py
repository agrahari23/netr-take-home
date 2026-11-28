"""Displayed numbers must add up, and units must read correctly."""
import pytest

from app.metrics_service.services.common import apportion, pts, pts_int


@pytest.mark.parametrize("total,parts,expected", [
    # The tile on Nov 14: 26.09 = organic 24.53 + sponsored 1.56. Naive rounding gives 25 + 2 = 27 != 26.
    # Largest remainder: floors 24 + 1 = 25, one point left, goes to the bigger remainder (.56 > .53) -> 24 + 2.
    (0.2609, [0.2453, 0.0156], (26, [24, 2])),
    # Protein bar x Bengaluru change: -12.72 = -11.53 + -1.19 -> -13 = -12 + -1 (already adds up)
    (-0.1272, [-0.1153, -0.0119], (-13, [-12, -1])),
    # Two halves: 27.0 = 13.5 + 13.5 -> naive 14 + 14 = 28; must be 27
    (0.27, [0.135, 0.135], (27, [13, 14])),
    # Nothing measured on one side
    (0.0, [0.0, 0.0], (0, [0, 0])),
])
def test_parts_add_up_to_the_rounded_total(total, parts, expected):
    t, p = apportion(total, parts)
    assert (t, p) == expected
    assert sum(p) == t


@pytest.mark.parametrize("n,signed,text", [
    (1, True, "+1 pt"), (-1, True, "-1 pt"), (0, True, "+0 pts"), (20, True, "+20 pts"), (21, False, "21 pts"),
])
def test_point_units(n, signed, text):
    assert pts_int(n, signed) == text


def test_pts_rounds_then_picks_unit():
    assert pts(0.0049) == "+0 pts"   # rounds to 0
    assert pts(-0.0051) == "-1 pt"   # rounds to -1
