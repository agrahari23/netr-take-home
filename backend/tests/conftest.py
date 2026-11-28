"""Test setup. Every test runs against its own throwaway SQLite file, never data/quickshelf.db.

DB_PATH must be set before anything imports app.config.db (the engine is created at import).
"""
import asyncio
import os
import tempfile

os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="qs-tests-"), "test.db")

import pytest  # noqa: E402

from app.config.db import Base, engine  # noqa: E402
from app import models  # noqa: E402,F401  (registers tables)


def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


@pytest.fixture
def db():
    reset_db()
    yield


@pytest.fixture
def fast_retries(monkeypatch):
    """No real waiting in tests: backoff and Retry-After become ~0. Behaviour (what is retried,
    what counts as an attempt) is unchanged; only the sleeps shrink."""
    import app.crawl_service.worker as W
    monkeypatch.setattr(W, "backoff", lambda attempt: 0)
    monkeypatch.setattr(W, "retry_after", lambda resp: 0.001)
    yield


def run_crawl(fake, start, end, **kw):
    """Run the real crawler against a FakeQuickShelf."""
    from app.crawl_service.crawler import crawl

    async def go():
        async with fake.client() as client:
            return await crawl(client, start, end, workers=kw.pop("workers", 3), rps=kw.pop("rps", 1000.0), **kw)
    return asyncio.run(go())
