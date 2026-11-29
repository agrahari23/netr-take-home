"""Run ONE generated SELECT against the snapshot, with hard limits enforced by SQLite itself."""
import sqlite3
import time
from typing import List, NamedTuple

from app.ask_service.repos.snapshot import open_snapshot
from app.config.ask import SQL_MAX_CELL_CHARS, SQL_MAX_CHARS, SQL_MAX_ROWS, SQL_TIMEOUT_S

_TABLES = {"shelf", "searches", "stores", "keywords"}

# Allow-list, so anything that can build huge values (zeroblob, printf, group_concat...) or touch files is out.
_FUNCTIONS = {"count", "sum", "avg", "min", "max", "total", "round", "abs", "coalesce", "ifnull", "nullif", "iif",
              "lower", "upper", "trim", "length", "substr", "instr", "like", "date", "strftime", "julianday",
              "row_number", "rank", "dense_rank", "lag", "lead"}

# sqlite3 doesn't export this code on Python 3.9 (value from sqlite3.h).
_SQLITE_FUNCTION = 31


class SqlRejected(ValueError):
    """The query isn't allowed or failed. The message is safe to show the model, so it can fix the query."""


class SqlResult(NamedTuple):
    columns: List[str]
    rows: List[list]
    truncated: bool


def _authorizer(tables_read: set):
    def allow(action, arg1, arg2, dbname, source):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            if arg1 in _TABLES:
                tables_read.add(arg1)
                return sqlite3.SQLITE_OK
            # A CTE or subquery reports its own alias, not a real table. The only other real table in the
            # snapshot is SQLite's own catalogue.
            return sqlite3.SQLITE_DENY if (arg1 or "").lower().startswith("sqlite_") else sqlite3.SQLITE_OK
        if action == _SQLITE_FUNCTION and (arg2 or "").lower() in _FUNCTIONS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY      # writes, ATTACH, PRAGMA, recursion, other functions
    return allow


def _cell(v):
    if isinstance(v, bytes):
        return "(binary)"
    if isinstance(v, str) and len(v) > SQL_MAX_CELL_CHARS:
        return v[:SQL_MAX_CELL_CHARS] + "…"
    return v


def run_select(query: str, max_rows: int = SQL_MAX_ROWS, timeout_s: float = SQL_TIMEOUT_S) -> SqlResult:
    query = query.strip().rstrip(";").strip()
    if not query or len(query) > SQL_MAX_CHARS:
        raise SqlRejected("the query must be 1 to %d characters" % SQL_MAX_CHARS)
    if query.split(None, 1)[0].lower() not in ("select", "with"):
        raise SqlRejected("only a single SELECT is allowed")
    if "||" in query:       # repeated joining could build a gigabyte string inside one step, past the timeout
        raise SqlRejected("joining text with || isn't allowed; select the columns separately")

    conn = open_snapshot()
    try:
        tables_read: set = set()
        conn.set_authorizer(_authorizer(tables_read))
        deadline = time.monotonic() + timeout_s
        conn.set_progress_handler(lambda: time.monotonic() > deadline, 1000)
        try:
            cur = conn.execute(query)
            rows = cur.fetchmany(max_rows + 1)
        except (sqlite3.Error, sqlite3.Warning) as e:   # Warning: more than one statement (Python 3.9)
            if "interrupted" in str(e):
                raise SqlRejected("the query took longer than %gs; make it simpler" % timeout_s)
            raise SqlRejected("SQL error: %s" % e)
        if not tables_read:
            # SELECT 42 would otherwise let the model invent its own 'evidence'.
            raise SqlRejected("the query must read from a table")
        return SqlResult([c[0] for c in cur.description], [[_cell(v) for v in r] for r in rows[:max_rows]],
                         len(rows) > max_rows)
    finally:
        conn.close()
