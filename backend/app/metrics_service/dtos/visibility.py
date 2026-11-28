"""Trend, breakdown and competitor responses."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.metrics_service.dtos.common import Delta, Share, Window


class TrendPoint(BaseModel):
    day: str
    share: Share


class TrendOut(BaseModel):
    brand: str
    keyword: Optional[str]
    city: Optional[str]
    store_id: Optional[str]
    points: List[TrendPoint]


class BreakdownRow(BaseModel):
    group: str = Field(description="the keyword / store_id / city")
    label: Optional[str] = None
    monthly_searches: Optional[int] = None
    current: Share
    baseline: Share
    delta: Delta
    since: Optional[str] = Field(None, description="first day of a sustained drop/rise, if one is detected")
    top_gainer: Optional[str] = Field(None, description="competitor brand that gained the most first-screen share here")


class BreakdownOut(BaseModel):
    brand: str
    by: Literal["keyword", "store", "city"]
    current: Window
    baseline: Window
    rows: List[BreakdownRow] = Field(description="sorted: biggest loss first")


class BrandRow(BaseModel):
    brand: str
    current: Share
    baseline: Share
    delta: Delta
    since: Optional[str] = None


class CompetitorsOut(BaseModel):
    keyword: Optional[str]
    city: Optional[str]
    store_id: Optional[str]
    current: Window
    baseline: Window
    brands: List[BrandRow] = Field(description="sorted: biggest gain first")
