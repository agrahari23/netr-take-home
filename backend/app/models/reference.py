"""Reference data from /v1/stores and /v1/keywords."""
from typing import Optional

from sqlalchemy import Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.config.db import Base
from app.models.base import utcnow


class Store(Base):
    __tablename__ = "stores"
    store_id: Mapped[str] = mapped_column(String, primary_key=True)
    name: Mapped[Optional[str]] = mapped_column(String)
    city: Mapped[Optional[str]] = mapped_column(String)
    lat: Mapped[Optional[float]] = mapped_column(Float)
    lng: Mapped[Optional[float]] = mapped_column(Float)
    # Set by the alias check: if this store is a duplicate of another, points to the one we keep.
    # NULL = this store is canonical. Every aggregate filters `canonical_store_id IS NULL`.
    canonical_store_id: Mapped[Optional[str]] = mapped_column(ForeignKey("stores.store_id"))
    updated_at: Mapped[str] = mapped_column(String, default=utcnow, onupdate=utcnow)


class Keyword(Base):
    __tablename__ = "keywords"
    keyword: Mapped[str] = mapped_column(String, primary_key=True)
    monthly_searches: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_at: Mapped[str] = mapped_column(String, default=utcnow, onupdate=utcnow)
