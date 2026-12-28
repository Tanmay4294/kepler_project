"""Tests for per-IP sliding-window rate limiting middleware."""
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def _make_client(tmp_path: Path, *, trust_proxy: bool = False, enabled: bool = True) -> TestClient:
    settings = Settings(
        database_path=tmp_path / "fg.sqlite3",
        storage_dir=tmp_path / "uploads",
        tesseract_cmd=None,
        rate_limit_enabled=enabled,
        trust_proxy_headers=trust_proxy,
    )
    return TestClient(create_app(settings))


def test_session_creation_rate_limit_returns_429(tmp_path: Path) -> None:
    with _make_client(tmp_path) as client:
        for _ in range(10):
            assert client.post("/sessions").status_code == 201
        blocked = client.post("/sessions")
        assert blocked.status_code == 429
        assert blocked.json()["code"] == "rate_limited"
        assert int(blocked.headers["Retry-After"]) >= 1
        # Health checks remain exempt.
        assert client.get("/health").status_code == 200


def test_rate_limit_isolates_forwarded_ips_when_enabled(tmp_path: Path) -> None:
    with _make_client(tmp_path, trust_proxy=True) as client:
        for _ in range(10):
            assert client.post("/sessions", headers={"X-Forwarded-For": "203.0.113.10"}).status_code == 201
        assert client.post("/sessions", headers={"X-Forwarded-For": "203.0.113.10"}).status_code == 429
        assert client.post("/sessions", headers={"X-Forwarded-For": "203.0.113.20"}).status_code == 201


def test_rate_limit_can_be_disabled(tmp_path: Path) -> None:
    with _make_client(tmp_path, enabled=False) as client:
        for _ in range(12):
            assert client.post("/sessions").status_code == 201
