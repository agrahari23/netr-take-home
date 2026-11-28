"""Database schema (single source of truth; tables are created from these models).

Layers:
  reference   stores, keywords                  - from /v1/stores, /v1/keywords
  crawl       crawl_runs, crawl_jobs            - work queue; makes resume + idempotency work
  audit       raw_responses                     - every HTTP attempt, as received
  clean       serp_results                      - validated rows the page + ask-box read
  checks      serp_coverage, check_runs,        - what was / wasn't measured, and why
              check_results

Timestamps are ISO-8601 UTC strings; `day` is 'YYYY-MM-DD' (the platform's day, not crawl time).
"""
from app.models.base import utcnow
from app.models.reference import Store, Keyword
from app.models.crawl import RUN_STATUSES, JOB_STATUSES, CrawlRun, CrawlJob
from app.models.audit import RawResponse
from app.models.results import SerpResult
from app.models.checks import COVERAGE_STATUSES, SerpCoverage, CheckRun, CheckResult

__all__ = ["utcnow", "Store", "Keyword", "RUN_STATUSES", "JOB_STATUSES", "CrawlRun", "CrawlJob", "RawResponse", "SerpResult", "COVERAGE_STATUSES", "SerpCoverage", "CheckRun", "CheckResult"]
