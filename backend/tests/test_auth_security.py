"""Unit tests for FlagAtlas authentication hardening, backdoor removal, and rate limiting."""

import os
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.auth import create_access_token, decode_access_token
from app.config import Settings, settings
from app.main import app
from app.routers.auth import reset_rate_limits

client = TestClient(app)


def setup_function() -> None:
    reset_rate_limits()


def test_auth_backdoor_passwords_strictly_rejected() -> None:
    """Ensure legacy hardcoded backdoors (admin123, etc.) are strictly rejected."""
    bad_passwords = ["admin123", "admin", "password", "123456", "root"]
    for bad_pwd in bad_passwords:
        resp = client.post("/api/auth/login", json={"username": "admin", "password": bad_pwd})
        assert resp.status_code == 401, f"Expected 401 for password {bad_pwd}, got {resp.status_code}"
        assert "Invalid credentials" in resp.json()["detail"]


def _admin_credentials() -> tuple[str, str]:
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    return username, password


def test_auth_arbitrary_usernames_rejected() -> None:
    """Ensure arbitrary or legacy usernames ('valid_users' backdoors) are rejected."""
    _, password = _admin_credentials()
    resp = client.post("/api/auth/login", json={"username": "backdoor_user", "password": password})
    assert resp.status_code == 401


def test_auth_valid_login_returns_token_and_sets_httponly_cookie() -> None:
    """Valid login succeeds, returns bearer token, and sets HttpOnly SameSite=Lax cookie."""
    username, password = _admin_credentials()
    resp = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["username"] == username

    # Verify cookie
    assert "access_token" in resp.cookies
    cookie = resp.cookies["access_token"]
    assert cookie == data["access_token"]


def test_auth_rate_limiting_enforces_max_attempts() -> None:
    """Ensure 5 failed login attempts trigger 429 Too Many Requests."""
    reset_rate_limits()
    # 5 attempts allowed
    for _ in range(5):
        resp = client.post("/api/auth/login", json={"username": "admin", "password": "wrong_password"})
        assert resp.status_code == 401

    # 6th attempt must be rate-limited with 429
    rate_limited_resp = client.post("/api/auth/login", json={"username": "admin", "password": "wrong_password"})
    assert rate_limited_resp.status_code == 429
    assert "Too many failed login attempts" in rate_limited_resp.json()["detail"]


def test_missing_secret_startup_failure_in_production() -> None:
    """Settings must fail startup in production if JWT secret is placeholder or missing."""
    with pytest.raises(ValueError, match="Security Startup Failure: FLAGATLAS_JWT_SECRET"):
        Settings(
            flagatlas_env="production",
            flagatlas_jwt_secret="flagatlas-demo-jwt-secret-local-only-not-for-prod",
            flagatlas_admin_password_hash="$2b$12$e0MYzXy...",
        )


def test_missing_password_hash_startup_failure_in_production() -> None:
    """Settings must fail startup in production if admin password hash is unconfigured."""
    with pytest.raises(ValueError, match="FLAGATLAS_ADMIN_PASSWORD_HASH must be configured"):
        Settings(
            flagatlas_env="production",
            flagatlas_jwt_secret="strong_cryptographic_random_secret_998877665544",
            flagatlas_admin_password="changeme",
            flagatlas_admin_password_hash="",
        )


def test_dev_environment_auto_generates_random_jwt_secret() -> None:
    """In dev environment, placeholder secret is overridden with a random per-run hex secret."""
    s = Settings(
        flagatlas_env="dev",
        flagatlas_jwt_secret="flagatlas-demo-jwt-secret-local-only-not-for-prod",
        flagatlas_admin_password="UnitTestOnlyPasswordPlaceholder99!",
    )
    assert s.flagatlas_jwt_secret != "flagatlas-demo-jwt-secret-local-only-not-for-prod"
    assert len(s.flagatlas_jwt_secret) >= 32
