"""Sliding-window limit per client, so one open tab can't use up the model quota. In-process."""
import math
import threading
import time
from collections import deque
from typing import Deque, Dict, Optional

from app.config.ask import RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_S


class QuestionLimiter:
    def __init__(self, limit: int = RATE_LIMIT_REQUESTS, window_s: float = RATE_LIMIT_WINDOW_S, clock=time.monotonic):
        self._limit, self._window, self._clock = limit, window_s, clock
        self._hits: Dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def hit(self, client: str) -> Optional[int]:
        """None if allowed, else how many seconds to wait."""
        with self._lock:
            now = self._clock()
            for c in [c for c, h in self._hits.items() if now - h[-1] >= self._window]:
                del self._hits[c]       # forget idle clients, so this can't grow forever
            hits = self._hits.setdefault(client, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return max(1, math.ceil(self._window - (now - hits[0])))
            hits.append(now)
            return None
