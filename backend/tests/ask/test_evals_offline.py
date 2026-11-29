"""The eval set without a model: proves the hand-worked answers, the tools and the answer check agree."""
import re

import pytest

from app.ask_service.services.guardrails import blocked_reason, check_answer
from app.ask_service.services.tools import data_tools, decline_text
from tests.ask.eval_cases import CASES
from tests.ask.worlds import build

LOOKUPS = [c for c in CASES if c.gold]

# KNOWN LIMIT. These wrong answers use a real number that belongs to someone else (Brawn's +25 pts and Brawn's
# 50%). The check proves a number was looked up, not whose it is. The live evals test for exactly these mistakes.
REAL_NUMBER_WRONG_OWNER = {"where_lost_ground", "duplicate_store"}


@pytest.fixture(scope="module", params=["story", "gaps"])
def world(request):
    with build(request.param) as name:
        yield name


def lookups(world):
    """(case, evidence from its right lookup) for every lookup case in this fixture."""
    return [(c, data_tools()[c.gold[0]].invoke(c.gold[1])) for c in LOOKUPS if c.world == world]


def test_eval_set_is_complete():
    assert len(CASES) == 20
    assert len({c.id for c in CASES}) == len(CASES)
    assert all(c.gold or c.reason or c.status == "blocked" for c in CASES)


def test_the_right_lookup_returns_the_hand_worked_numbers(world):
    for c, ev in lookups(world):
        seen = {str(x) for row in ev.rows for x in row} | set(ev.notes)
        assert set(c.cells) <= seen, c.id
        assert c.gold[0] in c.tools, c.id


def test_share_lookups_put_the_numbers_on_our_row(world):
    """Finding the number somewhere isn't enough: it has to be Peakfuel's."""
    for c, ev in lookups(world):
        if c.gold[0] in ("get_share", "compare_periods"):
            ours = next(r for r in ev.rows if r[0] == "Peakfuel")
            assert all(x in ours or x in ev.notes for x in c.cells), c.id


def test_the_check_accepts_the_right_answers(world):
    for c, ev in lookups(world):
        assert check_answer(c.good, [ev]) == [], c.id


def test_the_check_rejects_wrong_answers_except_the_known_limit(world):
    for c, ev in lookups(world):
        caught = bool(check_answer(c.wrong, [ev]))
        assert caught == (c.id not in REAL_NUMBER_WRONG_OWNER), c.id


def test_declined_and_blocked_wording():
    with build("story"):
        for c in (c for c in CASES if not c.gold):
            text = decline_text(c.reason) if c.reason else blocked_reason(c.turns[0])
            assert text and all(re.search(p, text) for p in c.must), c.id
