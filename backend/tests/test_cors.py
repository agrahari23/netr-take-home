"""CORS: the browser frontend must be allowed; unknown sites must not be."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


@pytest.mark.parametrize("origin", [
    "http://localhost:5173", "http://127.0.0.1:5173",   # vite dev
    "http://localhost:5174", "http://127.0.0.1:5174",   # vite dev when 5173 is busy
    "http://localhost:4173", "http://127.0.0.1:4173",   # vite preview
])
def test_frontend_origins_are_allowed(origin):
    r = client.get("/health", headers={"Origin": origin})
    assert r.headers.get("access-control-allow-origin") == origin


@pytest.mark.parametrize("method", ["GET", "POST"])
def test_preflight_allows_dashboard_and_askbox_methods(method):
    r = client.options("/health", headers={"Origin": "http://localhost:5173",
                                          "Access-Control-Request-Method": method,
                                          "Access-Control-Request-Headers": "content-type"})
    assert r.status_code == 200
    assert method in r.headers["access-control-allow-methods"]
    assert "content-type" in r.headers["access-control-allow-headers"].lower()


def test_unknown_origin_gets_no_cors_header():
    r = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_extra_origin_from_env(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "https://dash.example.com/, https://other.example.com")
    from app.config.settings import cors_origins
    o = cors_origins()
    assert "https://dash.example.com" in o and "https://other.example.com" in o   # trailing slash/space stripped
    assert "http://localhost:5173" in o                                            # defaults kept
