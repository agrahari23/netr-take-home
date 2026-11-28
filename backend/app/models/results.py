"""Clean, validated rows the page and ask-box read."""
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, ForeignKeyConstraint, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.config.db import Base


class SerpResult(Base):
    """One slot on screen. Written per page: DELETE rows for (store,kw,day,page) then INSERT,
    in the same transaction that marks the job done -> re-running a page can't duplicate."""
    __tablename__ = "serp_results"
    __table_args__ = (
        ForeignKeyConstraint(["store_id", "keyword", "day", "page"],
                             ["crawl_jobs.store_id", "crawl_jobs.keyword", "crawl_jobs.day", "crawl_jobs.page"]),
        Index("ix_serp_day_kw", "day", "keyword"),
        Index("ix_serp_brand_day", "brand", "day"),
        Index("ix_serp_product_day", "product_id", "day"),
    )
    store_id: Mapped[str] = mapped_column(String, primary_key=True)
    keyword: Mapped[str] = mapped_column(String, primary_key=True)
    day: Mapped[str] = mapped_column(String, primary_key=True)
    position: Mapped[int] = mapped_column(Integer, primary_key=True)
    page: Mapped[int] = mapped_column(Integer, nullable=False)
    product_id: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String)
    brand: Mapped[str] = mapped_column(String, nullable=False)
    price: Mapped[Optional[int]] = mapped_column(Integer)
    mrp: Mapped[Optional[int]] = mapped_column(Integer)
    in_stock: Mapped[bool] = mapped_column(Boolean, nullable=False)
    sponsored: Mapped[bool] = mapped_column(Boolean, nullable=False)
    raw_id: Mapped[Optional[int]] = mapped_column(ForeignKey("raw_responses.raw_id"))
