"""Check a draft answer against the data looked up for THIS question, before anyone sees it.

Every number, date and product/store id in the answer must appear in that data, with the same unit
(26% is not 26 pts), and 'up 3 pts' must not be 'down 3 pts'. It also rejects claims this data can't
support (what a brand spent or bought).

What it can't catch: a real number attached to the wrong thing ("Brawn 24%" when 24% is ours). That's what
the evals are for, and why the data is shown under every answer.
"""
import re
from typing import Iterable, List, NamedTuple, Set, Tuple

from app.ask_service.dtos import Evidence
from app.ask_service.services.guardrails.text import visible_text

_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
# Full names spelled out: "dec[a-z]*" would read "declined 13 pts" as December 13.
_MON = (r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
        r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?")
_ISO = re.compile(r"\b20\d\d-(\d\d)-(\d\d)(?:T[\d:+.Z-]*)?")
# 'Nov 4', 'Nov 4-10', 'November 14, 2026'. The range's end must not be a quantity ('Nov 4-10%').
_MONTH_FIRST = re.compile(r"\b" + _MON + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:\s*[-–—]\s*(\d{1,2})\b(?!\s*(?:%|pts?\b|points?\b)))?"
                          r"(?:,?\s+20\d\d\b)?", re.I)
# '6 Nov', '4-6 Nov', '4 to 6 November 2026'
_DAY_FIRST = re.compile(r"\b(?:(\d{1,2})(?:st|nd|rd|th)?\s*(?:[-–—]|to)\s*)?(\d{1,2})(?:st|nd|rd|th)?\s+" + _MON + r"(?![a-z])(?:,?\s+20\d\d\b)?", re.I)
_ID = re.compile(r"\b[A-Z]{1,4}\d{1,5}\b")
_METRIC_PHRASE = re.compile(r"\b(?:top|first)[ -]8\b|\bpositions?\s+1\s*(?:-|–|to)\s*8\b", re.I)
_LIST_MARKER = re.compile(r"^\s*\d{1,2}[.)]\s+", re.M)

_NUM = r"\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
_QUANTITY = re.compile(r"(?<![A-Za-z0-9_.])(" + _NUM + r")\s*(?:(k\b)|"
                       r"((?:percentage[ -])?(?:points?|pts?)\b|pp\b)|(%|per ?cent\b))?", re.I)

_WORDS = {w: i + 2 for i, w in enumerate("two three four five six seven eight nine ten eleven twelve".split())}
_WORD_COUNT = re.compile(r"\b(" + "|".join(_WORDS) + r")\s+(?:\w+\s+)?(?:stores?|products?|brands?|keywords?|days?|"
                         r"searches|times|listings?|slots?|cities|outages?|drops?)\b", re.I)

_UP = r"up|rose|risen|rise of|gain(?:ed)?(?: of)?|increased?(?: of)?|grew|higher|▲|\+"
_DOWN = r"down|fell|fallen|fall of|drop(?:ped)?(?: of)?|lost|loss of|decreased?(?: of)?|declined?(?: of)?|lower|▼|[-−]"
_POINTS = r"\s*(?:percentage[ -])?(?:points?|pts?|pp)\b"
_DIRECTION = re.compile(r"(?:(?<!\w)(?P<up>" + _UP + r")|(?<!\w)(?P<down>" + _DOWN + r"))\s*(?:by\s+|about\s+)?"
                        r"(?P<n>\d+(?:\.\d+)?)" + _POINTS, re.I)

_CLAIMS = re.compile(r"\b(outbid|outspent|overspent|(?:increased|raised|boosted|cut)\s+(?:its|their|our)?\s*"
                     r"(?:ad\s+)?(?:spend|spending|budgets?|bids?)|bought\s+(?:\w+\s+){0,2}(?:ads?|slots?|placements?|"
                     r"visibility)|(?:paid|spent)\s+(?:more|less|heavily|₹|rs))", re.I)


class Facts(NamedTuple):
    dates: Set[Tuple[int, int]]
    ids: Set[str]
    pct: Set[float]
    pts: Set[float]
    plain: Set[float]
    moves: Set[Tuple[str, float]]   # ('up', 25.0)


def _take_dates(text: str):
    """(dates found, text with them removed), so the 12 in 'Nov 12' isn't treated as a quantity."""
    dates = set()

    def iso(m):
        dates.add((int(m.group(1)), int(m.group(2))))
        return " "

    def month_first(m):
        month = _MONTHS[m.group(1)[:3].lower()]
        dates.update((month, int(d)) for d in (m.group(2), m.group(3)) if d)
        return " "

    def day_first(m):
        month = _MONTHS[m.group(3)[:3].lower()]
        dates.update((month, int(d)) for d in (m.group(1), m.group(2)) if d)
        return " "

    text = _ISO.sub(iso, text)
    text = _MONTH_FIRST.sub(month_first, text)
    return dates, _DAY_FIRST.sub(day_first, text)


def extract(text: str) -> Facts:
    text = _LIST_MARKER.sub(" ", _METRIC_PHRASE.sub(" ", text))
    dates, text = _take_dates(text)
    ids = set(_ID.findall(text))
    text = _ID.sub(" ", text)
    f = Facts(dates, ids, set(), set(), set(), set())
    for m in _QUANTITY.finditer(text):
        n = float(m.group(1).replace(",", ""))
        if m.group(2):
            f.plain.add(n * 1000)
        else:
            (f.pts if m.group(3) else f.pct if m.group(4) else f.plain).add(n)
    f.plain.update(float(_WORDS[m.group(1).lower()]) for m in _WORD_COUNT.finditer(text))
    f.moves.update(("up" if m.group("up") else "down", float(m.group("n"))) for m in _DIRECTION.finditer(text))
    return f


def _evidence_text(e: Evidence) -> str:
    """Only what came from the data. Not the SQL or its column names: the model wrote those."""
    cells = [str(c) for row in e.rows for c in row if c is not None]
    return "\n".join([e.title, e.scope] + cells + e.notes)


def _found(n: float, known: Iterable[float]) -> bool:
    """Equal, or a correct rounding of a decimal we looked up (119.67 -> 120 or 119.7)."""
    decimals = len(("%g" % n).split(".")[1]) if "." in "%g" % n else 0
    tolerance = 0.5 * 10 ** -decimals + 1e-9
    return any(n == k or (k != int(k) and abs(n - k) <= tolerance) for k in known)


def _show(n: float) -> str:
    return "%d" % n if n == int(n) else str(n)


def check_answer(answer: str, evidence: List[Evidence], data_days: Iterable[str] = ()) -> List[str]:
    """Problems with the draft, in words the model can act on. Empty = OK to show."""
    answer = visible_text(answer)
    if not answer.strip():
        return ["the answer is empty"]
    if not evidence:
        return ["nothing was looked up, so there is nothing to answer from"]
    got, known = extract(answer), extract("\n".join(_evidence_text(e) for e in evidence))
    known.dates.update((int(d[5:7]), int(d[8:10])) for d in data_days)
    anything = known.plain | known.pct | known.pts

    problems = ["%s is not a date in the data you looked up" % ("%02d-%02d" % d) for d in sorted(got.dates - known.dates)]
    problems += ["%s is not in the data you looked up" % i for i in sorted(got.ids - known.ids)]
    for values, pool, unit in ((got.pct, known.pct, "%"), (got.pts, known.pts, " pts"), (got.plain, anything, "")):
        problems += ["%s%s is not in the data you looked up" % (_show(n), unit)
                     for n in sorted(values) if not _found(n, pool)]
    for way, n in sorted(got.moves):
        other = "down" if way == "up" else "up"
        if n and (way, n) not in known.moves and (other, n) in known.moves:
            problems.append("the data says %s %s pts, not %s" % (other, _show(n), way))
    claim = _CLAIMS.search(answer)
    if claim:
        problems.append("'%s' is a claim about spending, which this data can't show; say which slots a brand held"
                        % claim.group(0))
    return problems
