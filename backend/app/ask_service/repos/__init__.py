"""Read-only SQL for the ask-box. Import as `from app.ask_service import repos as R`."""
from app.ask_service.repos.snapshot import SCHEMA
from app.ask_service.repos.sql import SqlRejected, SqlResult, run_select

__all__ = ["SCHEMA", "SqlRejected", "SqlResult", "run_select"]
