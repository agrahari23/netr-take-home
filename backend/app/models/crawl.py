"""The work queue (crawl_jobs) and crawler runs: what makes resume + idempotency work."""
from typing import Optional

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.config.db import Base
from app.models.base import utcnow


RUN_STATUSES = ("running", "finished", "interrupted")
JOB_STATUSES = ("pending", "in_progress", "done", "failed", "rejected")


class CrawlRun(Base):
    """One invocation of the crawler. A restart = a new run that picks up the same queue."""
    __tablename__ = "crawl_runs"
    __table_args__ = (CheckConstraint(f"status IN {RUN_STATUSES}", name="ck_run_status"),)
    run_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[str] = mapped_column(String, default=utcnow)
    finished_at: Mapped[Optional[str]] = mapped_column(String)
    status: Mapped[str] = mapped_column(String, default="running")
    jobs_done: Mapped[int] = mapped_column(Integer, default=0)
    jobs_failed: Mapped[int] = mapped_column(Integer, default=0)
    requests_made: Mapped[int] = mapped_column(Integer, default=0)


class CrawlJob(Base):
    """One page of one search. The queue.

    Resume rule:   on start, in_progress -> pending (it crashed mid-flight), then work every pending.
    Seeding:       only page 1 is seeded. When page 1 succeeds, pages 2..ceil(total/8) are inserted
                   (INSERT OR IGNORE) in the same transaction, so has_next is never trusted.
    Terminal:      done | failed (retries exhausted, e.g. persistent 502) | rejected (bad data,
                   e.g. store_id mismatch). Terminal jobs are never re-fetched unless asked.
    """
    __tablename__ = "crawl_jobs"
    __table_args__ = (
        CheckConstraint(f"status IN {JOB_STATUSES}", name="ck_job_status"),
        CheckConstraint("page BETWEEN 1 AND 3", name="ck_job_page"),
        Index("ix_jobs_status", "status"),
    )
    store_id: Mapped[str] = mapped_column(ForeignKey("stores.store_id"), primary_key=True)
    keyword: Mapped[str] = mapped_column(ForeignKey("keywords.keyword"), primary_key=True)
    day: Mapped[str] = mapped_column(String, primary_key=True)
    page: Mapped[int] = mapped_column(Integer, primary_key=True)
    status: Mapped[str] = mapped_column(String, default="pending", nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_http: Mapped[Optional[int]] = mapped_column(Integer)
    last_error: Mapped[Optional[str]] = mapped_column(String)  # soft_empty | store_mismatch | http_502 | timeout ...
    total_reported: Mapped[Optional[int]] = mapped_column(Integer)  # `total` this page reported; checks compare across pages
    run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crawl_runs.run_id"))  # last run that touched it
    updated_at: Mapped[str] = mapped_column(String, default=utcnow, onupdate=utcnow)
