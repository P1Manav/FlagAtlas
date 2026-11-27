"""Comprehensive Verification Tests for V2 Logic Remediation (Dependencies, Flaws, Access, CSRF)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token
from app.main import app
from app.routers.access_graph import STALE_KEY_DAYS_THRESHOLD
from app.routers.flags import get_resolved_dependencies
from app.self_flags import set_self_flag_state


@pytest.fixture
def auth_client() -> TestClient:
    import os
    from app.config import settings
    client = TestClient(app)
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME", "admin")
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


def test_resolved_dependencies_sources():
    """Verify that dependencies are resolved with proper attribution (API, policy, or fallback)."""
    # promo_discount_engine has policy rule and fallback
    deps = get_resolved_dependencies("promo_discount_engine")
    assert len(deps) > 0
    sources = {d["source"] for d in deps}
    # Must be either policy_rule, flagsmith_api, or static_fallback
    assert sources.issubset({"policy_rule", "flagsmith_api", "static_fallback"})
    assert any(d["flag"] == "new_checkout_flow" for d in deps)


def test_generic_attack_surface_flaw_detection(auth_client: TestClient):
    """Verify that attack surface dynamically computes flaws and classifies vulnerability."""
    resp = auth_client.get("/api/attack-surface")
    assert resp.status_code == 200
    data = resp.json()

    assert "flaws" in data
    flaws = data["flaws"]
    assert len(flaws) >= 2

    # Check structure of dynamically discovered flaws
    for f in flaws:
        assert "flaw_id" in f
        assert "endpoint" in f
        assert "status" in f
        assert f["status"] in ("vulnerable", "guarded")
        assert "severity" in f
        assert "probe_executed" in f


def test_over_privileged_access_rule(auth_client: TestClient):
    """Verify that sole admin is not falsely flagged as over-privileged, and rule is labeled."""
    from unittest.mock import patch
    from app.routers import access_graph

    with patch.object(access_graph.admin_client, "get_organisation_users") as mock_users:
        mock_users.return_value = [
            {"id": 1, "email": "admin@flagatlas.example.invalid", "role": "ADMIN", "last_login": "2026-11-27T00:00:00Z"}
        ]
        resp = auth_client.get("/api/access-graph")
        assert resp.status_code == 200
        data = resp.json()

        assert "over_privileged_rule" in data
        assert "least-privilege" in data["over_privileged_rule"]

        users = data["users"]
        assert len(users) >= 1
        # For a clean/default single admin deployment, single admin should not be over-privileged
        if len(users) == 1:
            assert users[0]["over_privileged"] is False


def test_csrf_header_enforcement():
    """Verify that cookie-authenticated mutating requests require CSRF header."""
    client = TestClient(app)
    # Generate token and set in cookie only (no Authorization bearer header)
    token = create_access_token({"sub": "admin"})
    client.cookies.set("access_token", token)

    # Attempt POST without CSRF header -> should be 403 Forbidden
    resp_no_csrf = client.post("/api/actions/preview", json={
        "feature_state_id": 1,
        "environment": "staging",
        "enabled": True,
        "reason": "Test without CSRF",
    })
    assert resp_no_csrf.status_code == 403
    assert "CSRF" in resp_no_csrf.json().get("detail", "")

    # Attempt POST with X-FlagAtlas-CSRF header -> should proceed past auth/CSRF check
    resp_with_csrf = client.post(
        "/api/actions/preview",
        json={
            "feature_state_id": 999999,
            "environment": "staging",
            "enabled": True,
            "reason": "Test with CSRF",
        },
        headers={"X-FlagAtlas-CSRF": "1"},
    )
    # Status code will not be 403 CSRF error (can be 404/500/200 depending on feature_state_id existence)
    assert resp_with_csrf.status_code != 403


def test_demo_reset_keeps_ledger_valid():
    """Verify that reset_demo_state records DEMO_RESET and leaves the ledger hash chain valid."""
    from app.db.ledger import verify_ledger_chain
    from scripts.reset_demo import reset_demo_state

    # Execute reset
    exit_code = reset_demo_state()
    assert exit_code == 0

    # Verify that ledger is mathematically valid
    verify_res = verify_ledger_chain()
    assert verify_res.get("valid") is True
    assert verify_res.get("count", 0) > 0
    assert "error" not in verify_res or verify_res["error"] is None
