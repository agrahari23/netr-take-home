"""Work out 'yesterday' and 'this week' in code, not in the model.

The page treats the latest day in the data as 'yesterday'. Told that only in the prompt, a live model still
used the day before. So the actual dates are attached to the question itself.
"""
import re
from datetime import date, timedelta
from typing import List


def date_hint(question: str, days: List[str]) -> str:
    """E.g. '[Dates: yesterday = 2026-11-14]', or '' if there's nothing to work out."""
    first, last = days[0], days[-1]

    def back(n: int) -> str:
        return (date.fromisoformat(last) - timedelta(days=n)).isoformat()

    def window(start: str, end: str) -> str:
        return "%s to %s" % (max(start, first), end) if end >= first else "before the data starts"

    meanings = [
        (r"day before yesterday", window(back(1), back(1)).split(" to ")[-1]),
        (r"(?<!day before )yesterday", last), (r"today", last), (r"right now", last), (r"latest day", last),
        (r"this week", window(back(6), last)), (r"last week", window(back(13), back(7))),
    ]
    found = ["%s = %s" % (re.sub(r"\(.*?\)", "", p), value) for p, value in meanings
             if re.search(r"\b" + p + r"\b", question, re.I)]
    return "[Dates: %s]" % "; ".join(found) if found else ""
