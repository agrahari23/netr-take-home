"""Stock routes."""
from fastapi import APIRouter, Depends, Query

from app.metrics_service import dtos as D
from app.metrics_service import services as S
from app.metrics_service.controllers.deps import Ref

router = APIRouter()


@router.get("/stock/outages", response_model=D.OutagesOut, summary="Sustained out-of-stock runs")
def get_outages(brand: str = Query(S.BRAND),
                min_days: int = Query(S.OUTAGE_MIN_DAYS, ge=1, le=31, description="consecutive fully-out days"),
                min_sightings: int = Query(S.OUTAGE_MIN_SIGHTINGS, ge=1, le=500,
                                           description="out-of-stock sightings across those days"),
                ref: Ref = Depends(Ref)):
    return S.outages(ref.brand(brand), min_days, min_sightings)
