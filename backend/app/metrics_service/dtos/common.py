"""Building blocks shared by every response.

Conventions:
  * share values are fractions 0..1 of first-screen slots (positions 1-8), weighted by monthly searches
  * a value is None (null) when NOTHING was measured for it, never 0
  * every metric carries `coverage` so the reader knows how much of it was actually measured
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field


class Coverage(BaseModel):
    searches_expected: int = Field(description="store x keyword x day searches in scope")
    searches_measured: int = Field(description="of those, first screen actually collected")
    searches_partial: int = Field(0, description="measured, but only page 1 (positions 9+ missing; first screen is complete)")
    searches_empty: int = Field(0, description="measured, and the platform returned 0 results")
    weight_measured_pct: Optional[float] = Field(
        None, description="share of search volume (by monthly searches) that was measured, 0..1")


class Share(BaseModel):
    state: Literal["ok", "no_results", "not_measured"] = Field(
        description="ok = numbers below are real; no_results = measured, the search returned nothing "
                    "(there is no shelf to win); not_measured = we have no data. Numbers are null unless ok.")
    total: Optional[float] = Field(None, description="organic + sponsored, 0..1; null unless state == ok")
    organic: Optional[float] = Field(None, description="earned slots")
    sponsored: Optional[float] = Field(None, description="paid slots")
    in_stock: Optional[float] = Field(None, description="slots where the product was also in stock")
    coverage: Coverage


class Delta(BaseModel):
    total: Optional[float] = None
    organic: Optional[float] = None
    sponsored: Optional[float] = None


class Window(BaseModel):
    start: str
    end: str
