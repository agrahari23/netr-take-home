"""One module per check. Each takes the loaded crawl + a Report, and adds its findings."""
from app.checks_service.checks.consistency import page_consistency
from app.checks_service.checks.coverage import build_coverage
from app.checks_service.checks.duplicates import aliases
from app.checks_service.checks.identity import rejected
from app.checks_service.checks.not_measured import not_measured
from app.checks_service.checks.refetch import refetch

__all__ = ["page_consistency", "build_coverage", "aliases", "rejected", "not_measured", "refetch"]
