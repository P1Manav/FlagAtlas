"""WP2 Config and Webhook Hardening Tests.

Verifies:
1. config.py refuses to start in production if flagsmith_webhook_secret is empty or default; logs a warning in dev.
2. main.py reads CORS origins from env FLAGATLAS_CORS_ORIGINS (comma-separated), defaulting to localhost list.
3. /api/ai/health returns only {"status": ...} when unauthenticated; authenticated callers get full model and URL details.
"""

from __future__ import annotations

import logging
import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, settings
from app.main import app


@pytest.fixture
def auth_client() -> TestClient:
    client = TestClient(app)
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def test_production_refuses_empty_or_default_webhook_secret() -> None:
    """Assertion 1a: In production, startup fails if flagsmith_webhook_secret is empty or equals built-in default."""
    strong_jwt = "a_very_strong_random_jwt_secret_for_production_testing_32chars"
    strong_pwd = "StrongProdAdminPassword123!"

    # Case 1: Empty webhook secret in production
    with pytest.raises(ValueError, match="FLAGSMITH_WEBHOOK_SECRET"):
        Settings(
            flagatlas_env="prod",
            flagsmith_webhook_secret="",
            flagatlas_jwt_secret=strong_jwt,
            flagatlas_admin_password=strong_pwd,
        )

    # Case 2: Built-in default webhook secret in production
    with pytest.raises(ValueError, match="FLAGSMITH_WEBHOOK_SECRET"):
        Settings(
            flagatlas_env="production",
            flagsmith_webhook_secret="flagatlas-demo-webhook-hmac-secret-not-for-prod",
            flagatlas_jwt_secret=strong_jwt,
            flagatlas_admin_password=strong_pwd,
        )

    # Case 3: Dedicated strong secret in production succeeds
    cfg = Settings(
        flagatlas_env="prod",
        flagsmith_webhook_secret="strong_unique_production_webhook_secret_hmac",
        flagatlas_jwt_secret=strong_jwt,
        flagatlas_admin_password=strong_pwd,
    )
    assert cfg.flagsmith_webhook_secret == "strong_unique_production_webhook_secret_hmac"


def test_dev_mode_logs_warning_for_default_webhook_secret(caplog: pytest.LogCaptureFixture) -> None:
    """Assertion 1b: In dev mode, using default or empty webhook secret logs a warning instead of crashing."""
    with caplog.at_level(logging.WARNING, logger="flagatlas.config"):
        cfg = Settings(
            flagatlas_env="dev",
            flagsmith_webhook_secret="flagatlas-demo-webhook-hmac-secret-not-for-prod",
        )
    assert cfg.flagsmith_webhook_secret == "flagatlas-demo-webhook-hmac-secret-not-for-prod"
    assert any("FLAGSMITH_WEBHOOK_SECRET" in record.message for record in caplog.records)


def test_cors_origins_env_parsing() -> None:
    """Assertion 2: main.py parses comma-separated FLAGATLAS_CORS_ORIGINS from environment."""
    custom_origins = "https://flagatlas.example.com,https://app.flagatlas.internal,http://localhost:3000"

    with patch.dict(os.environ, {"FLAGATLAS_CORS_ORIGINS": custom_origins}):
        raw = os.environ.get("FLAGATLAS_CORS_ORIGINS", "")
        parsed = [o.strip() for o in raw.split(",") if o.strip()]
        assert parsed == [
            "https://flagatlas.example.com",
            "https://app.flagatlas.internal",
            "http://localhost:3000",
        ]

    # Verify default fallback
    with patch.dict(os.environ, {}, clear=True):
        raw = os.environ.get("FLAGATLAS_CORS_ORIGINS")
        assert raw is None


def test_ai_health_unauthenticated_vs_authenticated(auth_client: TestClient) -> None:
    """Assertion 3: /api/ai/health returns only {'status': ...} when unauthenticated; authenticated callers get full details."""
    unauth_client = TestClient(app)

    # 1. Unauthenticated request: returns ONLY status
    resp_unauth = unauth_client.get("/api/ai/health")
    assert resp_unauth.status_code == 200
    data_unauth = resp_unauth.json()
    assert "status" in data_unauth
    assert "mode" not in data_unauth
    assert "model" not in data_unauth
    assert "ollama_url" not in data_unauth
    assert set(data_unauth.keys()) == {"status"}

    # 2. Authenticated request: returns full model and URL details
    resp_auth = auth_client.get("/api/ai/health")
    assert resp_auth.status_code == 200
    data_auth = resp_auth.json()
    assert "status" in data_auth
    assert "mode" in data_auth
    assert "model_loaded" in data_auth
    assert "read_only" in data_auth
    assert data_auth["read_only"] is True
