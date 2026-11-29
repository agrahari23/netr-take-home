"""What a tool looked up. The model answers from exactly this, the number check compares the answer
against exactly this, and the reader can open exactly this under the answer."""
from typing import List, Optional, Union

from pydantic import BaseModel, Field

Cell = Optional[Union[int, float, str]]


class Evidence(BaseModel):
    tool: str
    title: str = Field(description="what was looked up, in words")
    scope: str = Field("", description="keyword / place / dates it covers")
    columns: List[str] = []
    rows: List[List[Cell]] = []
    notes: List[str] = Field(default=[], description="caveats: what wasn't measured, duplicates, truncation")
    sql: Optional[str] = Field(None, description="the generated query, when the SQL tool was used")
