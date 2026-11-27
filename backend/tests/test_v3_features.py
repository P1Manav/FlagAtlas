"""V3 Feature & Regression Unit Tests: Setup Health, Self-Flags Sync, Collector Tags/Ledger, Action Env Lookup."""

from __future__ import annotations

import logging
import os
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app import self_flags
from app.collector import collector
from app.config import settings
from app.db.ledger import verify_ledger_chain
from app.db.session import get_connection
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


def test_setup_health_endpoint_returns_eight_checks(auth_client: TestClient) -> None:
    """GET /api/setup/health returns structured onboarding checklist + URLs."""
    resp = auth_client.get("/api/setup/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "checks" in data
    ids = [c["id"] for c in data["checks"]]
    for expected in (
        "flagsmith_api",
        "flagsmith_ui",
        "seeded",
        "webhook",
        "collector",
        "demo_shop",
        "ollama",
        "ledger",
    ):
        assert expected in ids, f"Missing setup check: {expected}"
    assert "urls" in data
    assert "flagsmith_ui" in data["urls"]
    assert "scenario_lab" in data["urls"]


def test_self_flags_refresh_logs_error_and_marks_stale_on_failure(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When Flagsmith is unreachable, refresh_self_flags logs error, marks stale=True, and keeps last state."""
    self_flags.set_self_flag_state("flagatlas_leak_radar", False)
    mock_client = MagicMock()
    mock_client.get_projects.side_effect = ConnectionError("Flagsmith offline simulated")
    mock_client.get_env_feature_states.side_effect = ConnectionError("Flagsmith offline simulated")

    with patch("app.collector.client.FlagsmithAdminClient", return_value=mock_client):
        with caplog.at_level(logging.WARNING, logger="flagatlas.self_flags"):
            status_obj = self_flags.refresh_self_flags()

    assert status_obj["stale"] is True
    assert status_obj["last_error"] is not None
    assert "ConnectionError" in status_obj["last_error"]
    assert self_flags.is_self_flag_enabled("flagatlas_leak_radar") is False
    assert any("Self-flags refresh from Flagsmith failed" in r.message for r in caplog.records)

    # Restore default enabled state and verify integer feature ID resolution
    mock_client_ok = MagicMock()
    mock_client_ok.get_projects.return_value = [{"id": 99, "name": "FlagAtlas Self-Flags"}]
    mock_client_ok.get_features.return_value = [{"id": 501, "name": "flagatlas_leak_radar"}]
    mock_client_ok.get_environments.return_value = [{"api_key": "self_key"}]
    mock_client_ok.get_env_feature_states.return_value = [
        {"feature": 501, "enabled": True, "feature_state_value": None}
    ]
    with patch("app.collector.client.FlagsmithAdminClient", return_value=mock_client_ok):
        status_ok = self_flags.refresh_self_flags()

    assert status_ok["stale"] is False
    assert status_ok["last_error"] is None
    assert self_flags.is_self_flag_enabled("flagatlas_leak_radar") is True


def test_collector_resolves_integer_tags_and_nested_ledger_append(tmp_path, monkeypatch) -> None:
    """sync_flagsmith_state resolves Flagsmith integer tag IDs and appends ledger inside open transaction."""
    from app.db.session import init_db

    test_db = tmp_path / "collector_test.db"
    monkeypatch.setattr(settings, "flagatlas_db_path", str(test_db))
    init_db()

    mock_admin = MagicMock()
    mock_admin.get_projects.return_value = [{"id": 1, "name": "DemoShop App"}]
    mock_admin.get_environments.return_value = [{"id": 1, "name": "Production", "api_key": "prod_k"}]
    mock_admin.get_tags.return_value = [{"id": 7, "label": "security"}, {"id": 8, "label": "payments"}]
    mock_admin.get_features.return_value = [
        {
            "id": 42,
            "name": "payment_auth_required",
            "description": "Payment guard",
            "is_server_key_only": False,
            "owners": [{"id": 1, "email": "admin@flagatlas.local"}],
            "tags": [7, 8],
        }
    ]
    mock_admin.get_env_feature_states.return_value = [
        {"id": 1001, "feature": 42, "enabled": True, "feature_state_value": "strict", "version": 1}
    ]

    with patch.object(collector, "admin_client", mock_admin):
        res = collector.sync_flagsmith_state(actor="unit_test")

    assert res["status"] == "ok"
    assert res["changes_detected"] == 1
    assert verify_ledger_chain(db_path=str(test_db))["valid"] is True

    conn = get_connection()
    try:
        row = conn.execute("SELECT tags, owners FROM flag_snapshots WHERE name = 'payment_auth_required'").fetchone()
        assert row is not None
        assert "security" in row["tags"]
        assert "payments" in row["tags"]
        assert "admin@flagatlas.local" in row["owners"]
    finally:
        conn.close()


def test_action_preview_resolves_case_insensitive_env_and_migration_block(auth_client: TestClient) -> None:
    """POST /api/actions/preview resolves lowercase 'production' against 'Production' snapshot and checks migrations."""
    resp = auth_client.post(
        "/api/actions/preview",
        json={
            "flag_name": "unapplied_db_schema_gate",
            "environment": "production",
            "enabled": True,
            "reason": "Unit test migration gatekeeper",
        },
    )
    # Works if seeded live Flagsmith is reachable; if Flagsmith offline returns 400 with clean detail (never 404 env mismatch)
    assert resp.status_code in (200, 400), resp.text
    if resp.status_code == 200:
        data = resp.json()
        assert data["flag_name"] == "unapplied_db_schema_gate"
        assert data["migration_check"]["blocked"] is True
