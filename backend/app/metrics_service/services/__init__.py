"""Metric logic. The controllers and the ask-box both call these, so they always agree.
Import as `from app.metrics_service import services as S`."""
from app.metrics_service.services.common import (BRAND, OUTAGE_MIN_DAYS, OUTAGE_MIN_SIGHTINGS, default_windows,
                                                 latest_day)
from app.metrics_service.services.losses import losses
from app.metrics_service.services.reference import meta, quality, serp
from app.metrics_service.services.share import Data, change_point, daily_series, delta, share, top_gainer
from app.metrics_service.services.stock import Run, detect_runs, outages
from app.metrics_service.services.summary import summary
from app.metrics_service.services.visibility import breakdown, competitors, trend

__all__ = ["losses", "BRAND", "OUTAGE_MIN_DAYS", "OUTAGE_MIN_SIGHTINGS", "default_windows", "latest_day", "meta", "quality",
           "serp", "Data", "change_point", "daily_series", "delta", "share", "top_gainer", "outages", "Run", "detect_runs", "summary",
           "breakdown", "competitors", "trend"]
