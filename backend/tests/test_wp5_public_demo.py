"""WP5 Hosting Readiness & Public Demo Mode Tests.

Verifies:
1. When FLAGATLAS_PUBLIC_DEMO=1, all mutating endpoints return HTTP 403 "public demo is read-only":
   - /api/actions/preview
   - /api/actions/approve
   - /api/actions/apply
   - /api/actions/undo
   - /api/sandbox/run
   - /api/sandbox/postman
   - /api/preview/toggle
2. Policy auto-reverts are disabled when public demo mode is active.
3. System /health endpoint reports public_demo=True.
"""

from __future__ import annotations

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.policy.engine import evaluate_policies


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


def test_public_demo_blocks_mutating_actions(auth_client: TestClient) -> None:
    """Assertion 1: Action Service mutating endpoints return 403 'public demo is read-only'."""
    with patch.object(settings, "flagatlas_public_demo", True):
        # 1. Preview
        r_prev = auth_client.post(
            "/api/actions/preview",
            json={"flag_name": "debug_mode", "environment": "production", "target_state": {"enabled": True}},
        )
        assert r_prev.status_code == 403
        assert "public demo is read-only" in r_prev.json()["detail"].lower()

        # 2. Approve
        r_appr = auth_client.post(
            "/api/actions/approve",
            json={"diff_id": "test_diff_123", "diff_hash": "a" * 64},
        )
        assert r_appr.status_code == 403
        assert "public demo is read-only" in r_appr.json()["detail"].lower()

        # 3. Apply
        r_appl = auth_client.post(
            "/api/actions/apply",
            json={"diff_id": "test_diff_123", "diff_hash": "a" * 64},
        )
        assert r_appl.status_code == 403
        assert "public demo is read-only" in r_appl.json()["detail"].lower()

        # 4. Undo
        r_undo = auth_client.post(
            "/api/actions/undo",
            json={"action_id": "act_test_123"},
        )
        assert r_undo.status_code == 403
        assert "public demo is read-only" in r_undo.json()["detail"].lower()


def test_public_demo_blocks_sandbox_and_preview_toggle(auth_client: TestClient) -> None:
    """Assertion 2: Sandbox runs and staging toggle previews return 403 'public demo is read-only'."""
    with patch.object(settings, "flagatlas_public_demo", True):
        # Sandbox run
        r_sand = auth_client.post(
            "/api/sandbox/run",
            json={"target_url": "http://127.0.0.1:8200", "test_type": "tamper"},
        )
        assert r_sand.status_code == 403
        assert "public demo is read-only" in r_sand.json()["detail"].lower()

        # Sandbox postman
        r_post = auth_client.post(
            "/api/sandbox/postman",
            json={
                "target_url": "http://127.0.0.1:8200",
                "endpoint": "/products",
                "flag_name": "debug_mode",
                "environment": "development",
            },
        )
        assert r_post.status_code == 403
        assert "public demo is read-only" in r_post.json()["detail"].lower()

        # Preview toggle
        r_togg = auth_client.post(
            "/api/preview/toggle",
            json={"component_id": "banner", "flag_name": "debug_mode", "environment": "staging"},
        )
        assert r_togg.status_code == 403
        assert "public demo is read-only" in r_togg.json()["detail"].lower()


def test_public_demo_disables_policy_auto_revert() -> None:
    """Assertion 3: Policy evaluation never attempts live Flagsmith auto-reverts when public demo is active."""
    with patch.object(settings, "flagatlas_public_demo", True), \
         patch("app.policy.engine.apply_action") as mock_apply:
        res = evaluate_policies(auto_revert_enabled=True)
        assert mock_apply.call_count == 0


def test_health_reports_public_demo_state() -> None:
    """Assertion 4: /health reports public_demo boolean field matching settings."""
    client = TestClient(app)
    with patch.object(settings, "flagatlas_public_demo", True):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["public_demo"] is True

    with patch.object(settings, "flagatlas_public_demo", False):
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["public_demo"] is False
