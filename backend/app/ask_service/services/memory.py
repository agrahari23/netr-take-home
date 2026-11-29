"""Memory for one chat: kept in this process only, never saved, gone after 30 idle minutes or a restart.

It exists so follow-ups like "and in Pune?" make sense. It is never a source of numbers: every question
looks its data up again, and the answer is checked against that lookup alone.
"""
import threading
import time
import uuid
from collections import OrderedDict, deque
from typing import Deque, List, NamedTuple, Optional, Tuple

from app.config.ask import MEMORY_MAX_SESSIONS, MEMORY_MAX_TURNS, MEMORY_TTL_S


class Turn(NamedTuple):
    question: str
    answer: str


class _Session:
    def __init__(self, now: float):
        self.turns: Deque[Turn] = deque(maxlen=MEMORY_MAX_TURNS)
        self.used = now


class ChatMemory:
    def __init__(self, ttl_s: float = MEMORY_TTL_S, max_sessions: int = MEMORY_MAX_SESSIONS, clock=time.monotonic):
        self._ttl, self._max, self._clock = ttl_s, max_sessions, clock
        self._sessions: "OrderedDict[str, _Session]" = OrderedDict()   # least recently used first
        self._lock = threading.Lock()   # FastAPI runs our handlers in several threads

    def open(self, session_id: Optional[str]) -> Tuple[str, List[Turn], bool]:
        """(session id, its turns, expired). Ids are always made here, so a caller can't choose one."""
        with self._lock:
            now = self._clock()
            while self._sessions and now - next(iter(self._sessions.values())).used > self._ttl:
                self._sessions.popitem(last=False)
            s = self._sessions.get(session_id) if session_id else None
            if s:
                s.used = now
                self._sessions.move_to_end(session_id)
                return session_id, list(s.turns), False
            new_id = uuid.uuid4().hex
            self._sessions[new_id] = _Session(now)
            while len(self._sessions) > self._max:
                self._sessions.popitem(last=False)
            return new_id, [], session_id is not None

    def add(self, session_id: str, question: str, answer: str) -> None:
        with self._lock:
            s = self._sessions.get(session_id)   # cleared while the answer was being written: stay cleared
            if s:
                s.turns.append(Turn(question, answer))

    def clear(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
