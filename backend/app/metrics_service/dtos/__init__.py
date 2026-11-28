"""Request/response models: the API's contract. Import as `from app.metrics_service import dtos as D`."""
from app.metrics_service.dtos.common import Coverage, Delta, Share, Window
from app.metrics_service.dtos.reference import (CheckItem, DayCoverage, KeywordOut, MetaOut, QualityOut,
                                                SerpOut, SerpRow, StoreOut)
from app.metrics_service.dtos.stock import Outage, OutagesOut
from app.metrics_service.dtos.summary import Finding, SummaryOut
from app.metrics_service.dtos.visibility import (BrandRow, BreakdownOut, BreakdownRow, CompetitorsOut, TrendOut,
                                                 TrendPoint)

__all__ = ["Coverage", "Delta", "Share", "Window", "CheckItem", "DayCoverage", "KeywordOut", "MetaOut",
           "QualityOut", "SerpOut", "SerpRow", "StoreOut", "Outage", "OutagesOut", "Finding", "SummaryOut",
           "BrandRow", "BreakdownOut", "BreakdownRow", "CompetitorsOut", "TrendOut", "TrendPoint"]
