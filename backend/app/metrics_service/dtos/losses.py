"""Where we lost ground: sustained drops per keyword x city, with the evidence for why."""
from typing import List, Optional

from pydantic import BaseModel, Field

from app.metrics_service.dtos.common import Delta, Share, Window


class Pair(BaseModel):
    keyword: str
    city: str


class Gainer(BaseModel):
    brand: str
    before: Share
    since: Share
    delta: Delta


class StockHit(BaseModel):
    product_id: str
    title: Optional[str]
    store_id: str
    store_name: Optional[str]
    out_since: str


class StoreLoss(BaseModel):
    store_id: str
    store_name: Optional[str]
    before: Share
    since: Share
    delta: Delta
    out_of_stock: List[str] = Field(description="product ids of ours ongoing out of stock at this store, in this keyword")


class Loss(BaseModel):
    keyword: str
    city: str
    monthly_searches: int
    since: str = Field(description="first day of the sustained drop (change-point)")
    before_window: Window = Field(description="the up-to-7 days before `since`")
    since_window: Window = Field(description="`since` to the latest day")
    before: Share
    since_share: Share
    delta: Delta
    gainer: Optional[Gainer] = Field(None, description="competitor whose share rose most over the same windows")
    stock: List[StockHit] = Field(description="our products in this keyword, out of stock now in this city")
    stores: List[StoreLoss] = Field(description="per-store detail (for expand)")


class LossesOut(BaseModel):
    brand: str
    latest_day: str
    losses: List[Loss] = Field(description="biggest volume-weighted loss first")
    stable_pairs: int = Field(description="keyword x city pairs with results and no sustained drop")
    no_results_pairs: List[Pair] = Field(description="pairs where the platform returned no results at all (no shelf to win)")
