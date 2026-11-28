"""Stock outage responses."""
from typing import List, Optional

from pydantic import BaseModel, Field


class Outage(BaseModel):
    product_id: str
    title: Optional[str]
    store_id: str
    store_name: Optional[str]
    city: Optional[str]
    start: str
    end: str
    days: int
    sightings: int = Field(description="times seen in search results during the outage, every one out of stock")
    ongoing: bool = Field(description="still out of stock on the latest day")
    first_screen_hits: int = Field(description="first-screen appearances while out of stock (visibility that can't sell)")
    keywords: List[str]


class OutagesOut(BaseModel):
    brand: str
    min_days: int
    min_sightings: int
    latest_day: Optional[str]
    outages: List[Outage] = Field(description="ongoing first, then longest")
