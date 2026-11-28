"""Read-side SQL only, no metric logic. Import as `from app.metrics_service import repos as R`."""
from app.metrics_service.repos.base import FIRST_SCREEN, BrandSlots, Filters, SearchRow
from app.metrics_service.repos.first_screen import brand_slots, searches
from app.metrics_service.repos.quality import (check_results, coverage_by_day, coverage_gaps_by_day,
                                               duplicate_store_names, latest_check_run, serp)
from app.metrics_service.repos.reference import brands, cities, days, duplicate_stores, keywords, stores
from app.metrics_service.repos.stock import product_stock

__all__ = ["FIRST_SCREEN", "BrandSlots", "Filters", "SearchRow", "brand_slots", "searches", "check_results",
           "coverage_by_day", "coverage_gaps_by_day", "duplicate_store_names", "latest_check_run", "serp", "brands", "cities", "days", "duplicate_stores",
           "keywords", "stores", "product_stock"]
