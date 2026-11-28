"""Meta, data quality and SERP drill-down responses."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class StoreOut(BaseModel):
    store_id: str
    name: Optional[str]
    city: Optional[str]


class KeywordOut(BaseModel):
    keyword: str
    monthly_searches: int


class MetaOut(BaseModel):
    metric_name: str = Field(description="label to show on every share number, e.g. 'First-screen share (top 8)'")
    metric_definition: str
    brand: str
    brands: List[str]
    days: List[str]
    latest_day: Optional[str]
    stores: List[StoreOut] = Field(description="canonical stores only (duplicates removed)")
    duplicate_stores: List[dict] = Field(description="[{store_id, counted_as}]")
    cities: List[str]
    keywords: List[KeywordOut]


class CheckItem(BaseModel):
    check_name: str
    status: Literal["pass", "warn", "fail"]
    scope: Optional[str]
    detail: Optional[str]


class DayCoverage(BaseModel):
    day: str
    complete: int = 0
    partial: int = 0
    empty: int = 0
    failed: int = 0
    pending: int = 0


class DataNote(BaseModel):
    kind: Literal["partial", "missing", "duplicate", "not_available", "untrusted"]
    day: Optional[str] = None
    text: str = Field(description="one plain-words line for the brand manager")
    short: Optional[str] = Field(None, description="a few words for the trust strip, e.g. 'Nov 9: top 8 only at 5 of 11 stores'")


class QualityOut(BaseModel):
    notes: List[DataNote] = Field(description="plain-words summary for the page; raw check output is in `checks`")
    stores_total: int = Field(description="canonical stores (duplicates counted once)")
    check_run_id: Optional[int]
    checked_at: Optional[str]
    verdict: Optional[Literal["trusted", "trusted_with_gaps", "untrusted"]]
    checks: List[CheckItem]
    coverage_by_day: List[DayCoverage]


class SerpRow(BaseModel):
    position: int
    product_id: str
    title: Optional[str]
    brand: str
    price: Optional[int]
    mrp: Optional[int]
    in_stock: bool
    sponsored: bool


class SerpOut(BaseModel):
    store_id: str
    keyword: str
    day: str
    status: Optional[str] = Field(description="coverage status: complete | partial | empty | failed | pending")
    total: Optional[int]
    results: List[SerpRow]
