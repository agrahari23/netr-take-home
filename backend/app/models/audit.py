"""Every HTTP attempt, as received."""
from typing import Optional

from sqlalchemy import ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.config.db import Base
from app.models.base import utcnow


class RawResponse(Base):
    """Every attempt, including failures. Append-only; never read by the page."""
    __tablename__ = "raw_responses"
    __table_args__ = (Index("ix_raw_job", "store_id", "keyword", "day", "page"),)
    raw_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crawl_runs.run_id"))
    store_id: Mapped[str] = mapped_column(String, nullable=False)  # what we REQUESTED
    keyword: Mapped[str] = mapped_column(String, nullable=False)
    day: Mapped[str] = mapped_column(String, nullable=False)
    page: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(Integer)  # NULL = timeout / connection error
    outcome: Mapped[str] = mapped_column(String, nullable=False)  # ok | empty | soft_empty | store_mismatch | http_error | timeout | bad_json
    elapsed_ms: Mapped[Optional[int]] = mapped_column(Integer)
    body: Mapped[Optional[str]] = mapped_column(Text)
    fetched_at: Mapped[str] = mapped_column(String, default=utcnow)
