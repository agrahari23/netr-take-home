"""HTTP layer: one router per area, combined under /api."""
from fastapi import APIRouter

from app.metrics_service.controllers import reference, stock, visibility

router = APIRouter(prefix="/api", tags=["metrics"])
router.include_router(reference.router)
router.include_router(visibility.router)
router.include_router(stock.router)

__all__ = ["router"]
