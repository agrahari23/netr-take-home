"""Meta, quality, summary and SERP drill-down routes."""
from fastapi import APIRouter, Depends, Query

from app.metrics_service import dtos as D
from app.metrics_service import services as S
from app.metrics_service.controllers.deps import DAY, Ref

router = APIRouter()


@router.get("/meta", response_model=D.MetaOut, summary="Brand, days, stores, keywords in the data")
def get_meta(ref: Ref = Depends(Ref)):
    return S.meta()


@router.get("/quality", response_model=D.QualityOut, summary="Latest data-check verdict and what wasn't measured")
def get_quality():
    return S.quality()


@router.get("/summary", response_model=D.SummaryOut, summary="The morning message: yesterday, and what changed")
def get_summary(brand: str = Query(S.BRAND), ref: Ref = Depends(Ref)):
    return S.summary(ref.brand(brand))


@router.get("/serp", response_model=D.SerpOut, summary="The exact ranked list one shopper saw")
def get_serp(store_id: str = Query(...), keyword: str = Query(...), day: str = Query(..., pattern=DAY),
             ref: Ref = Depends(Ref)):
    return S.serp(ref.store(store_id), ref.keyword(keyword), ref.day(day))
