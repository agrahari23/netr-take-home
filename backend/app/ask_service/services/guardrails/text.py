"""Models sometimes use look-alike characters (a narrow space in '30 %', a non-breaking hyphen in 'Nov 4-6').
Make them plain, so the answer reads, copies and checks the same way however the model typed it."""
import html
import re
import unicodedata

_HYPHENS = dict.fromkeys(map(ord, "‐‑−"), "-")
_INVISIBLE = dict.fromkeys(map(ord, "​⁠﻿"), None)


_BR = re.compile(r"<br\s*/?>", re.I)
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_TABLE_RULE = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*$", re.M)
_LINE_START = re.compile(r"^[ \t]*(?:>[ \t]*)*(?:#{1,6}[ \t]+|[-*+][ \t]+)?", re.M)
_ESCAPE = re.compile(r"\\([!-/:-@\[-`{-~])")
_MARKS = re.compile(r"~~|[*_`]")


def visible_text(markdown: str) -> str:
    """Roughly what the reader sees once the Markdown is displayed. The answer check reads this, so formatting
    can't hide a figure ('__27%__') or split a phrase ('up **3 pts**'), and a '- ' bullet isn't a minus sign.
    Cells keep a | between them, so two neighbouring cells aren't read as one phrase."""
    text = _LINK.sub(r"\1", markdown)
    text = _TABLE_RULE.sub("", text)
    text = _LINE_START.sub("", text)
    return _ESCAPE.sub(r"\1", _MARKS.sub("", text))


def plain_text(text: str) -> str:
    """Clean characters only; Markdown is kept. HTML entities become characters (the browser would show
    '&#50;7%' as 27%, so the check has to see that too), and <br>, which we don't render, becomes a space."""
    text = _BR.sub(" ", html.unescape(text))
    text = text.translate({**_HYPHENS, **_INVISIBLE})
    text = "".join(" " if unicodedata.category(c) == "Zs" else c for c in text)
    return re.sub(r"(?<=\d) +%", "%", text).strip()
