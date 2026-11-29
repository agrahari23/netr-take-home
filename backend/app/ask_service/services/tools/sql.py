"""Text-to-SQL tool, for counts, prices and listings the other tools don't cover."""
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.ask_service.dtos import Evidence
from app.ask_service.repos import SCHEMA, SqlRejected, run_select
from app.ask_service.services.tools import scope as sc
from app.config.ask import SQL_MAX_CHARS
from app.metrics_service.services.common import window_text


class SqlArgs(BaseModel):
    query: str = Field(max_length=SQL_MAX_CHARS, description="one SQLite SELECT")


def run_sql(query) -> Evidence:
    ref = sc.load_ref()
    try:
        out = run_select(query)
    except SqlRejected as e:
        raise sc.ToolInputError(str(e))
    notes = ["Rows returned: %d." % len(out.rows)]
    if out.truncated:
        notes = ["Only the first %d rows are shown; there are more, so don't count or total them." % len(out.rows)]
    if not out.rows:
        notes.append("No matching rows. This isn't proof of zero: check the filters, and whether it was measured.")
    return Evidence(
        tool="run_sql", title="Database lookup", scope="data for %s" % window_text(ref.days[0], ref.days[-1]),
        columns=out.columns, rows=out.rows, sql=query,
        notes=notes + sc.gap_notes(ref.days[0], ref.days[-1], below_first_screen=True))


TOOLS = [StructuredTool.from_function(run_sql, args_schema=SqlArgs, description=(
    "Run one read-only SQLite SELECT, for counts, prices, positions and product listings ONLY. Never compute a "
    "share or percentage here (shares need search-volume weighting: use the share tools), and never use it to "
    "decide whether something is a sustained outage (use get_outages). Select only database columns and "
    "aggregates of them, never typed-in values. Use ROUND(x, 1) for averages. Tables:\n" + SCHEMA))]
