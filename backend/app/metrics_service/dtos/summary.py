"""The morning summary response."""
from typing import List, Literal, Optional

from pydantic import BaseModel

from app.metrics_service.dtos.common import Delta, Share, Window


class Finding(BaseModel):
    kind: Literal["loss", "gain", "competitor", "stock", "data"]
    severity: Literal["high", "medium", "low", "info"]
    text: str


class SummaryOut(BaseModel):
    brand: str
    day: str
    headline: str
    yesterday: Share
    baseline: Share
    baseline_window: Window
    delta: Delta
    findings: List[Finding]
    data_verdict: Optional[str]
