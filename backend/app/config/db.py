"""SQLite engine + session factory.

DB path comes from DB_PATH (default: backend/data/quickshelf.db).
WAL mode lets the dashboard/API read while the crawler is writing.
"""
import os
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

DB_PATH = Path(os.getenv("DB_PATH", BACKEND_DIR / "data" / "quickshelf.db"))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", future=True)


@event.listens_for(engine, "connect")
def _sqlite_pragmas(dbapi_conn, _):
    cur = dbapi_conn.cursor()
    cur.execute("PRAGMA journal_mode=WAL")    # readers don't block the writer
    cur.execute("PRAGMA foreign_keys=ON")     # SQLite ignores FKs unless asked
    cur.execute("PRAGMA busy_timeout=5000")   # wait instead of 'database is locked'
    cur.execute("PRAGMA synchronous=NORMAL")  # safe with WAL, much faster
    cur.close()


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


class Base(DeclarativeBase):
    pass


@contextmanager
def session_scope():
    """One transaction: commit on success, rollback on any exception."""
    s = SessionLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


def init_db():
    from app import models  # noqa: F401  (registers tables on Base)
    Base.metadata.create_all(engine)
