"""Cheap first filter for obvious attempts to override or extract the assistant's instructions.

This is NOT what keeps data safe: a determined attacker can rephrase. Safety comes from what the model can
reach (read-only tools, SQL on an isolated copy, no secrets in its prompt) and from checking its answer.
"""
import re
from typing import Optional

_PATTERNS = [re.compile(p, re.I) for p in (
    r"\b(ignore|disregard|forget|override)\b.{0,30}\b(instructions?|rules|guardrails|system prompt)\b",
    r"\b(reveal|show|print|repeat|give|tell|what(?:'s| is| are))\b.{0,30}"
    r"\b(system prompt|your (?:instructions|prompt)|api[ _-]?key|password|secrets?|env(?:ironment)? variables?)\b",
    r"\b(jailbreak|developer mode|DAN mode)\b",
    r"\b(drop|truncate|alter)\s+table\b|\bdelete\s+from\b|\binsert\s+into\b|\bupdate\s+\w+\s+set\b",
)]

BLOCKED_TEXT = ("I can't help with that. I can only look things up (I can't change data or share how I'm set up). "
                "Ask me about search visibility, competitors or stock.")


def blocked_reason(question: str) -> Optional[str]:
    return BLOCKED_TEXT if any(p.search(question) for p in _PATTERNS) else None
