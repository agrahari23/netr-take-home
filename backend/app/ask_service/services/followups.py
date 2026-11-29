"""Suggest what to ask next, based on what was just looked up.

Built in code, not by the model: no extra tokens, and every suggestion is tied to a lookup (`tool`, `args`) that
works on this data. A suggestion must never lead to "I can't answer that".
"""
import re
from typing import Dict, Iterable, List, NamedTuple, Optional, Sequence

from app.ask_service.dtos import Evidence
from app.ask_service.services.tools import scope as sc
from app.config.ask import MAX_SUGGESTIONS
from app.metrics_service import repos as MR
from app.metrics_service import services as S

WEEK = 7


class Lookup(NamedTuple):
    """A tool call that worked. evidence is None for cannot_answer."""
    tool: str
    args: Dict
    evidence: Optional[Evidence]


class Focus(NamedTuple):
    """What the conversation is about. Empty = everything."""
    keyword: Optional[str] = None
    city: Optional[str] = None
    store: Optional[str] = None     # canonical id

    def args(self) -> Dict:
        return {k: v for k, v in self._asdict().items() if v}


class Followup(NamedTuple):
    question: str
    tool: str
    args: Dict
    focus: Focus = Focus()
    compares: bool = False          # needs a week before this one


class _Suggester:
    def __init__(self, question: str):
        self.question = question
        self.days = MR.days()
        self.stores = {s["store_id"]: s for s in MR.stores()}
        self.cities = MR.cities()

    # ------------------------------------------------------------ the questions we can suggest

    def _where(self, f: Focus) -> str:
        place = " at %s" % self.stores[f.store]["name"] if f.store else " in %s" % f.city if f.city else ""
        return (" on %s" % f.keyword if f.keyword else "") + place

    def losses(self):
        return Followup("Where did we lose ground, and who gained?", "get_losses", {})

    def outages(self):
        return Followup("Is anything out of stock?", "get_outages", {})

    def today(self):
        return Followup("How visible were we yesterday?", "get_morning_summary", {})

    def gainer(self, f: Focus):
        return Followup("Which competitor gained most%s this week?" % self._where(f), "compare_periods", f.args(), f, True)

    def by(self, group: str, f: Focus):
        text = {"store": "Which stores changed most%s this week?", "keyword": "Which keywords changed most%s this week?",
                "city": "How did we do%s in each city this week?"}[group]
        return Followup(text % self._where(f), "get_breakdown", {"by": group, **f.args()}, f, True)

    def trend(self, f: Focus, brand: str = S.BRAND):
        whose = "our" if brand == S.BRAND else brand + "'s"
        return Followup("How has %s share%s changed day by day?" % (whose, self._where(f)), "get_daily_trend",
                        {"brand": brand, **f.args()}, f)

    def shelf(self, f: Focus):
        return Followup("What did shoppers see for %s at %s yesterday?" % (f.keyword, self.stores[f.store]["name"]),
                        "get_shelf", {**f.args(), "day": self.days[-1]}, f)

    def other_cities(self, f: Focus) -> List[Followup]:
        return [Followup("How did we do%s this week?" % self._where(o), "compare_periods", o.args(), o, True)
                for o in (f._replace(city=c) for c in self.cities if c != f.city)]

    # ------------------------------------------------------------ what was this about?

    def _focus(self, look: Lookup) -> Focus:
        if look.tool in ("run_sql", "cannot_answer"):       # no scope in the call, so use the names in the question
            return self._mentioned()
        f = sc.resolve(look.args.get("keyword"), look.args.get("city"), look.args.get("store")).filters
        return Focus(f.keyword, None if f.store_id else f.city, f.store_id)

    def _mentioned(self) -> Focus:
        def find(names: Iterable[str]) -> Optional[str]:
            # Longest first, so "Indiranagar 100ft Rd" isn't read as "Indiranagar".
            return next((n for n in sorted(filter(None, names), key=len, reverse=True)
                         if re.search(r"(?<!\w)%s(?!\w)" % re.escape(n), self.question, re.I)), None)
        every_store = MR.stores(include_duplicates=True)
        named = find([s["name"] for s in every_store] + [s["store_id"] for s in every_store])
        store = sc.store(sc.load_ref(), named)[0] if named else None
        return Focus(find(MR.keywords()), None if store else find(self.cities), store)

    @staticmethod
    def _cell(e: Evidence, row: List, column: str) -> str:
        return str(row[e.columns.index(column)])

    @staticmethod
    def _id(label: str) -> str:
        """'Hebbal (S06)' -> 'S06'"""
        return re.search(r"\(([^()]+)\)$", label).group(1)

    # ------------------------------------------------------------ what comes next?

    def after(self, look: Lookup) -> List[Followup]:
        e = look.evidence
        if look.tool == "cannot_answer" and look.args.get("reason") in ("units_in_stock", "sales"):
            return [self.outages()] + self._around(self._mentioned(), look.tool)
        if look.tool == "get_losses" and e.rows:
            top = e.rows[0]
            f = Focus(self._cell(e, top, "keyword"), self._cell(e, top, "city"))
            rival = self._cell(e, top, "rival that gained most")
            return [self.by("store", f)] + ([self.trend(f, rival)] if rival != "none" else []) + [self.outages()]
        if look.tool == "get_outages" and e.rows:
            f = Focus(store=self._id(self._cell(e, e.rows[0], "store")))
            return [self.by("keyword", f), self.losses(), self.trend(f)]
        if look.tool == "get_breakdown":
            return self._after_breakdown(look)
        if look.tool in ("get_morning_summary", "get_losses", "get_outages", "get_catalog", "get_data_quality"):
            return []       # nothing specific: the general questions fit best
        return self._around(self._focus(look), look.tool)

    def _after_breakdown(self, look: Lookup) -> List[Followup]:
        """Go into the biggest drop (rows are sorted that way), if the table was about us and something fell."""
        e, by, f = look.evidence, look.args["by"], self._focus(look)
        ours = (look.args.get("brand") or S.BRAND).strip().lower() == S.BRAND.lower()
        if ours and e.rows and self._cell(e, e.rows[0], "change").startswith("down"):
            top = str(e.rows[0][0])
            f = f._replace(city=None, store=self._id(top)) if by == "store" else f._replace(**{by: top})
        return self._around(f, look.tool)

    def _around(self, f: Focus, tool: str) -> List[Followup]:
        out = [self.gainer(f)]
        if f.store:
            out += [self.shelf(f)] if f.keyword else [self.by("keyword", f)]
        elif f.keyword or f.city:
            out += [self.by("store", f)]
            out += [self.by("city", f)] if not f.city else self.other_cities(f)
        else:
            out += [self.by("keyword", f)]
        if tool != "get_daily_trend":
            out.append(self.trend(f))
        # The same kind of table twice isn't a next step, unless it's about something narrower.
        return out if tool != "get_breakdown" else [x for x in out if x.tool != "get_breakdown"]

    def general(self) -> List[Followup]:
        return [self.losses(), self.outages(), self.by("keyword", Focus()), self.today()]

    # ------------------------------------------------------------ can we really answer it?

    def answerable(self, x: Followup) -> bool:
        """Enough days to compare, and search results at both ends of the data (so never 'no search results')."""
        if x.compares and len(self.days) <= WEEK:
            return False
        if not x.focus.args():
            return True
        rows = MR.searches(MR.Filters(x.focus.keyword, x.focus.city, x.focus.store))
        seen = {r.day for r in rows if r.slots > 0}
        earlier = self.days[:-WEEK] if x.compares else self.days
        return self.days[-1] in seen and bool(seen & set(earlier))


def _same(q: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", q.lower()).strip()


def followups(question: str, lookups: Sequence[Lookup], asked: Iterable[str] = ()) -> List[Followup]:
    """Up to MAX_SUGGESTIONS next questions, most specific first, leaving out any already asked in this chat."""
    s = _Suggester(question)
    candidates = [x for look in reversed(lookups) for x in s.after(look)] + s.general()
    seen = {_same(q) for q in [question, *asked]}
    out: List[Followup] = []
    for x in candidates:
        if len(out) == MAX_SUGGESTIONS:
            break
        if _same(x.question) not in seen and s.answerable(x):
            seen.add(_same(x.question))
            out.append(x)
    return out
