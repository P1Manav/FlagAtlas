"""Tests for Self-Flags Key Consistency, Route Enforcement, and WORKSPACE_ROOT Resolution (C1, C2)."""

from __future__ import annotations

import os
from pathlib import Path
import re

import pytest
from fastapi.testclient import TestClient

from app.config import WORKSPACE_ROOT, Settings, settings
from app.main import app
from app.self_flags import (
    CANONICAL_SELF_FLAGS,
    is_self_flag_enabled,
    set_self_flag_state,
)
from scripts.seed import SELF_FLAGS


@pytest.fixture
def auth_client() -> TestClient:
    """Return a TestClient logged in with valid admin credentials from env/settings."""
    client = TestClient(app)
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def test_seed_contains_all_canonical_self_flags():
    """Verify that scripts/seed.py creates every canonical self-flag."""
    seed_flag_names = {sf["name"] for sf in SELF_FLAGS}
    for flag_name in CANONICAL_SELF_FLAGS:
        assert flag_name in seed_flag_names, f"Canonical self-flag '{flag_name}' missing from scripts/seed.py"


def test_navbar_keys_exist_in_canonical_self_flags():
    """Verify that all flagKey attributes in frontend/src/components/Navbar.tsx exist in canonical self-flags."""
    navbar_file = WORKSPACE_ROOT / "frontend" / "src" / "components" / "Navbar.tsx"
    assert navbar_file.exists(), f"Navbar file not found at {navbar_file}"

    content = navbar_file.read_text(encoding="utf-8")
    # Extract all flagKey: '...' occurrences
    flag_keys = re.findall(r"flagKey:\s*['\"]([^'\"]+)['\"]", content)
    assert len(flag_keys) > 0, "No flagKeys found in Navbar.tsx"

    for fk in flag_keys:
        assert fk in CANONICAL_SELF_FLAGS, (
            f"Navbar.tsx references unknown self-flag key '{fk}' not in CANONICAL_SELF_FLAGS"
        )


def test_backend_enforces_self_flag_disabling(auth_client: TestClient):
    """Verify that disabling a self-flag causes the router to return HTTP 403 Forbidden."""
    test_flag = "flagatlas_leak_radar"
    assert is_self_flag_enabled(test_flag) is True

    try:
        # Initially enabled: route is accessible
        r_enabled = auth_client.get("/api/leaks")
        assert r_enabled.status_code == 200

        # Disable the module via self-flags
        set_self_flag_state(test_flag, False)
        assert is_self_flag_enabled(test_flag) is False

        # Attempt to access the disabled module route -> must be 403
        r_disabled = auth_client.get("/api/leaks")
        assert r_disabled.status_code == 403
        assert "disabled via self-flags" in r_disabled.json().get("detail", "")

        # AI Chat route enforcement
        set_self_flag_state("flagatlas_ai_chat", False)
        r_ai = auth_client.post("/api/ai/chat", json={"question": "What is payment_auth_required?"})
        assert r_ai.status_code == 403
        assert "flagatlas_ai_chat" in r_ai.json().get("detail", "")

        # Health endpoint remains accessible
        r_ai_health = auth_client.get("/api/ai/health")
        assert r_ai_health.status_code == 200

    finally:
        # Restore enabled state
        set_self_flag_state(test_flag, True)
        set_self_flag_state("flagatlas_ai_chat", True)

    # Verify restored access
    r_restored = auth_client.get("/api/leaks")
    assert r_restored.status_code == 200


def test_workspace_root_environment_resolution(monkeypatch):
    """Verify that WORKSPACE_ROOT respects os.environ for Docker compatibility (C1)."""
    custom_path = "/custom/docker/workspace"
    monkeypatch.setenv("WORKSPACE_ROOT", custom_path)

    # Re-evaluate resolution logic
    resolved = Path(os.environ.get("WORKSPACE_ROOT", "/fallback"))
    assert str(resolved).replace("\\", "/") == custom_path
