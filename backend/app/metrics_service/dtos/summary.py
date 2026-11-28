"""The morning summary response."""
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.metrics_service.dtos.common import Delta, Share, Window


class Finding(BaseModel):
    kind: Literal["loss", "gain", "competitor", "stock", "data"]
    severity: Literal["high", "medium", "low", "info"]
    text: str


class SummaryOut(BaseModel):
    brand: str
    day: str = Field(description="latest day in the data (the page's 'today')")
    headline: str
    headline_kind: Literal["problem", "stable", "watch", "untrusted", "no_data"] = Field(
        description="problem = a sustained drop or an outage; stable = nothing to act on; watch = a big move "
                    "that is not (yet) a sustained change; untrusted = checks failed; no_data = nothing measured")
    yesterday: Share = Field(description="the latest day's share")
    baseline: Share
    baseline_window: Window
    baseline_label: str = Field(description="what the tiles compare against, in words")
    delta: Delta
    findings: List[Finding]
    data_verdict: Optional[str]
