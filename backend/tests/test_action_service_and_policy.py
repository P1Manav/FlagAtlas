"""Dedicated unit and API tests for Policy Engine, Action Service, and rate limiting."""

from __future__ import annotations

import json
import pytest
from fastapi.testclient import TestClient

from app.actions.service import (
    compute_diff_hash,
    preview_action,
    approve_action,
    apply_action,
    undo_action,
)
from app.auth import create_access_token
from app.db.session import init_db, get_connection
from app.main import app
from app.policy.engine import evaluate_policies

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_db_for_test():
    init_db()


def test_action_service_diff_hash_integrity():
    """Diff hash must be deterministic based on canonical JSON."""
    payload1 = {
        "feature_state_id": 1001,
        "environment": "production",
        "flag_name": "payment_auth_required",
        "before": {"id": 1001, "enabled": True},
        "after": {"id": 1001, "enabled": False},
    }
    payload2 = {
        "after": {"enabled": False, "id": 1001},
        "before": {"enabled": True, "id": 1001},
        "environment": "production",
        "feature_state_id": 1001,
        "flag_name": "payment_auth_required",
    }
    hash1 = compute_diff_hash(payload1)
    hash2 = compute_diff_hash(payload2)
    assert hash1 == hash2, "Canonical JSON hashing must be key-order independent"


def test_action_service_approval_gate_unbypassable():
    """Attempting to apply an unapproved action must raise HTTP 409 conflict."""
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO action_requests (id, diff_hash, feature_state_id, environment, flag_name, before_state, after_state, reason, created_at, status)
                VALUES ('test_unapproved_01', 'dummyhash123', 999, 'production', 'test_flag', '{"enabled": true}', '{"enabled": false}', 'test', '2026-11-28T00:00:00Z', 'previewed')
                """
            )
    finally:
        conn.close()

    # Attempting to apply without approval must fail with 409
    with pytest.raises(Exception) as exc_info:
        apply_action("test_unapproved_01", "dummyhash123", username="admin")
    assert "must be approved prior to apply" in str(exc_info.value)


def test_policy_engine_evaluation_nominal():
    """Policy engine evaluates violations without crashing."""
    result = evaluate_policies(auto_revert_enabled=False)
    assert isinstance(result, dict)
    assert "violations" in result
    assert "total_violations" in result


def test_action_service_rate_limiter():
    """Action service endpoints enforce rate limiting (30 requests/min)."""
    token = create_access_token({"sub": "rate_limited_tester", "role": "admin"})
    headers = {"Authorization": f"Bearer {token}", "X-FlagAtlas-CSRF": "1"}

    # Fire 30 preview requests
    for i in range(30):
        resp = client.post(
            "/api/actions/preview",
            json={"flag_name": "payment_auth_required", "environment": "production", "enabled": False},
            headers=headers,
        )
        assert resp.status_code in (200, 400, 404, 422)

    # 31st request should be rate-limited with HTTP 429
    resp_blocked = client.post(
        "/api/actions/preview",
        json={"flag_name": "payment_auth_required", "environment": "production", "enabled": False},
        headers=headers,
    )
    assert resp_blocked.status_code == 429
    assert "rate limit exceeded" in resp_blocked.json()["detail"].lower()
