"""A fake QuickShelf server for tests, plugged into httpx via MockTransport (no sockets, no sleeps).

It serves the same JSON shapes as the real API: /health, /v1/stores, /v1/keywords and paginated
/v1/search (8 per page, `total` on every valid page). Tests script misbehaviour per page:

    fake.script(("S1", "oats", "2026-11-01", 1), [fake.soft_empty, fake.ok])   # first call soft-fails, then OK
    fake.always(("S2", "oats", "2026-11-01", 1), fake.status(502))             # every call 502s

Every request is logged in fake.calls so tests can count attempts.
"""
import json
from collections import defaultdict
from typing import Callable, Dict, List, Tuple

import httpx

PAGE = 8
PageKey = Tuple[str, str, str, int]


def row(pid, brand, sponsored=False, in_stock=True, price=100, mrp=100):
    """One result; position is assigned from list order by FakeQuickShelf."""
    return {"product_id": pid, "title": "%s %s" % (brand, pid), "brand": brand,
            "price": price, "mrp": mrp, "in_stock": in_stock, "sponsored": sponsored}


class FakeQuickShelf:
    def __init__(self, stores: List[dict], keywords: Dict[str, int], serps: Dict[Tuple[str, str, str], List[dict]]):
        self.stores, self.keywords = stores, keywords
        self.serps = serps                      # (store, keyword, day) -> full ranked list (all pages)
        self.scripts: Dict[PageKey, List[Callable]] = defaultdict(list)
        self.forever: Dict[PageKey, Callable] = {}
        self.calls: List[PageKey] = []
        self.other_calls: List[str] = []

    # ---------- scripting
    def script(self, key: PageKey, responders: List[Callable]):
        self.scripts[key].extend(responders)

    def always(self, key: PageKey, responder: Callable):
        self.forever[key] = responder

    def attempts(self, key: PageKey) -> int:
        return sum(1 for c in self.calls if c == key)

    # ---------- responders: (fake, key) -> httpx.Response
    @staticmethod
    def ok(fake, key):
        st, kw, day, page = key
        full = fake.serps.get((st, kw, day), [])
        chunk = [dict(r, position=(page - 1) * PAGE + i + 1)
                 for i, r in enumerate(full[(page - 1) * PAGE: page * PAGE])]
        return _json(200, {"store_id": st, "keyword": kw, "day": day, "page": page, "total": len(full),
                           "has_next": page * PAGE < len(full), "results": chunk})

    @staticmethod
    def soft_empty(fake, key):
        """200, empty, no `total`: the disguised failure."""
        st, kw, day, page = key
        return _json(200, {"store_id": st, "keyword": kw, "day": day, "page": page, "has_next": False, "results": []})

    @staticmethod
    def status(code, headers=None):
        return lambda fake, key: _json(code, {"error": "scripted %d" % code}, headers)

    @staticmethod
    def rate_limited(retry_after="0"):
        return FakeQuickShelf.status(429, {"Retry-After": retry_after})

    @staticmethod
    def moved(to_store, rows):
        """A valid-looking page that is actually another store's shelf."""
        def respond(fake, key):
            st, kw, day, page = key
            res = [dict(r, position=i + 1) for i, r in enumerate(rows)]
            return _json(200, {"store_id": to_store, "keyword": kw, "day": day, "page": page,
                               "total": len(rows), "has_next": False, "results": res})
        return respond

    # ---------- transport
    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path == "/health":
            return _json(200, {"ok": True})
        self.other_calls.append(path)
        if path == "/v1/stores":
            return _json(200, {"stores": self.stores})
        if path == "/v1/keywords":
            return _json(200, {"keywords": [{"keyword": k, "monthly_searches": v} for k, v in self.keywords.items()]})
        if path != "/v1/search":
            return _json(404, {"error": "not_found"})
        q = dict(request.url.params)
        try:
            key = (q["store"], q["keyword"], q["day"], int(q["page"]))
        except (KeyError, ValueError):
            return _json(400, {"error": "bad_request"})
        self.calls.append(key)
        if self.scripts.get(key):
            return self.scripts[key].pop(0)(self, key)
        if key in self.forever:
            return self.forever[key](self, key)
        return self.ok(self, key)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self.handler), base_url="http://fake-quickshelf")


def _json(code, body, headers=None):
    return httpx.Response(code, content=json.dumps(body).encode(),
                          headers={"Content-Type": "application/json", **(headers or {})})
