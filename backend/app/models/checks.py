"""Output of the checks step: coverage, check runs and their results."""
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.config.db import Base
from app.models.base import utcnow


COVERAGE_STATUSES = ("complete", "partial", "empty", "failed", "pending")


class SerpCoverage(Base):
    """One row per (store, keyword, day). Rebuilt from crawl_jobs by the checks step,
    never hand-maintained by the crawler, so it can't drift.

    complete  all expected pages done           partial  page 1 done, some later page failed
    empty     total == 0 (real 'no results')    failed   page 1 never succeeded -> NOT MEASURED
    pending   not crawled yet
    """
    __tablename__ = "serp_coverage"
    __table_args__ = (CheckConstraint(f"status IN {COVERAGE_STATUSES}", name="ck_cov_status"),)
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.store_id"), primary_key=True)
    keyword: Mapped[str] = mapped_column(ForeignKey("keywords.keyword"), primary_key=True)
    day: Mapped[str] = mapped_column(String, primary_key=True)
    total: Mapped[Optional[int]] = mapped_column(Integer)          # NULL = unknown (page 1 failed)
    pages_expected: Mapped[Optional[int]] = mapped_column(Integer)
    pages_ok: Mapped[int] = mapped_column(Integer, default=0)
    pages_failed: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String, nullable=False)
    first_screen_ok: Mapped[bool] = mapped_column(Boolean, default=False)  # positions 1-8 measured (page 1 done)


class CheckRun(Base):
    __tablename__ = "check_runs"
    check_run_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crawl_run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crawl_runs.run_id"))
    started_at: Mapped[str] = mapped_column(String, default=utcnow)
    finished_at: Mapped[Optional[str]] = mapped_column(String)
    verdict: Mapped[Optional[str]] = mapped_column(String)  # trusted | trusted_with_gaps | untrusted


class CheckResult(Base):
    """Each check run writes a fresh set; the page reads only the latest check_run_id."""
    __tablename__ = "check_results"
    __table_args__ = (
        CheckConstraint("status IN ('pass','warn','fail')", name="ck_check_status"),
        Index("ix_check_run", "check_run_id"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    check_run_id: Mapped[int] = mapped_column(ForeignKey("check_runs.check_run_id"), nullable=False)
    check_name: Mapped[str] = mapped_column(String, nullable=False)  # e.g. coverage, alias, page_consistency, refetch_sample
    scope: Mapped[Optional[str]] = mapped_column(String)            # e.g. 'store=S01 day=2026-11-09'
    status: Mapped[str] = mapped_column(String, nullable=False)
    detail: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String, default=utcnow)
