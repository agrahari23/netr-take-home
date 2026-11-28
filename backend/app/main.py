"""API entry point.

    cd backend && uvicorn app.main:app --reload --port 8000      # docs at http://127.0.0.1:8000/docs
"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config.db import init_db
from app.metrics_service.controllers import router as metrics_router

app = FastAPI(title="Peakfuel shelf monitor", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(metrics_router)
