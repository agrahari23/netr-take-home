"""API entry point.

    cd backend && uvicorn app.main:app --reload --port 8000      # docs at http://127.0.0.1:8000/docs
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ask_service.controllers import router as ask_router
from app.config.db import init_db
from app.config.settings import CORS_HEADERS, CORS_MAX_AGE, CORS_METHODS, cors_origins
from app.metrics_service.controllers import router as metrics_router

app = FastAPI(title="Peakfuel shelf monitor", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=CORS_METHODS,
    allow_headers=CORS_HEADERS,
    allow_credentials=False,   # no cookies/auth: nothing here can change the data
    max_age=CORS_MAX_AGE,
)


@app.on_event("startup")
def _startup():
    init_db()


@app.get("/health")
def health():
    return {"ok": True}


app.include_router(metrics_router)
app.include_router(ask_router)
