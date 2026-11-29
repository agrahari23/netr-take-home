"""The agent's tools. Every share number comes from metrics_service, so answers match the page."""
from typing import Dict

from langchain_core.tools import StructuredTool

from app.ask_service.services.tools import catalog, metrics, sql, stock
from app.ask_service.services.tools.decline import DECLINE_TOOL, decline_text, decline_tool
from app.ask_service.services.tools.scope import ToolInputError

QUALITY_TOOL = "get_data_quality"


def data_tools() -> Dict[str, StructuredTool]:
    return {t.name: t for t in metrics.TOOLS + stock.TOOLS + catalog.TOOLS + sql.TOOLS}


__all__ = ["data_tools", "decline_text", "decline_tool", "DECLINE_TOOL", "QUALITY_TOOL", "ToolInputError"]
