"""App settings read from the environment (backend/.env is loaded by app.config.db)."""
import os
from typing import List

# Vite dev server (5173, and 5174 when 5173 is taken) and `vite preview` (4173), on both local hostnames.
_DEFAULT_FRONTEND_ORIGINS = [
    "http://%s:%d" % (host, port)
    for host in ("localhost", "127.0.0.1")
    for port in (5173, 5174, 4173)
]


def cors_origins() -> List[str]:
    """Defaults + anything in CORS_ORIGINS (comma-separated, e.g. a deployed frontend URL)."""
    extra = [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
    return sorted(set(_DEFAULT_FRONTEND_ORIGINS + extra))


# GET for the dashboard, POST for the ask-box, OPTIONS for browser preflight.
CORS_METHODS = ["GET", "POST", "OPTIONS"]
CORS_HEADERS = ["Content-Type", "Accept"]
CORS_MAX_AGE = 600  # seconds the browser may cache a preflight
