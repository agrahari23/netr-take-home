"""Visibility routes: trend, breakdown, competitors."""
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query

from app.metrics_service import dtos as D
from app.metrics_service import repos as R
from app.metrics_service import services as S
from app.metrics_service.controllers.deps import DAY, Ref, resolve_windows, scope, window_params

router = APIRouter()


@router.get("/visibility/trend", response_model=D.TrendOut, summary="Daily first-screen share")
def get_trend(brand: str = Query(S.BRAND), start: Optional[str] = Query(None, pattern=DAY),
              end: Optional[str] = Query(None, pattern=DAY), sc=Depends(scope)):
    ref, f = sc
    ref.window(start, end)
    return S.trend(ref.brand(brand), R.Filters(keyword=f.keyword, city=f.city, store_id=f.store_id, start=start, end=end))


@router.get("/visibility/breakdown", response_model=D.BreakdownOut,
            summary="Where we gained/lost ground: current vs baseline window per keyword/store/city")
def get_breakdown(by: Literal["keyword", "store", "city"] = Query("keyword"), brand: str = Query(S.BRAND),
                  sc=Depends(scope), w=Depends(window_params)):
    ref, f = sc
    cur, base = resolve_windows(ref, *w)
    return S.breakdown(ref.brand(brand), by, f, cur, base)


@router.get("/competitors", response_model=D.CompetitorsOut, summary="Every brand's share, current vs baseline")
def get_competitors(sc=Depends(scope), w=Depends(window_params)):
    ref, f = sc
    cur, base = resolve_windows(ref, *w)
    return S.competitors(f, cur, base)


@router.get("/losses", response_model=D.LossesOut,
            summary="Where we lost ground: sustained drops per keyword x city, with gainer, stock and store detail")
def get_losses(brand: str = Query(S.BRAND), ref: Ref = Depends(Ref)):
    return S.losses(ref.brand(brand))
