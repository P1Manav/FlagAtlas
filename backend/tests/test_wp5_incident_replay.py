"""Unit Tests for WP5: Unified Incident Replay, Timeline API, and Ingestion."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.auth import create_access_token
from app.config import settings
from app.db.session import get_connection
from app.main import app

client = TestClient(app)


@pytest.fixture
def auth_headers():
    token = create_access_token({"sub": "admin", "username": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def seed_timeline_data():
    """Seed sample ledger changes, incidents, and policy violations into test database."""
    conn = get_connection()
    now = datetime.now(timezone.utc)
    t_flag = (now - timedelta(minutes=10)).isoformat()
    t_viol = (now - timedelta(minutes=8)).isoformat()
    t_error = (now - timedelta(minutes=5)).isoformat()

    try:
        with conn:
            # 1. Seed ledger entry
            conn.execute(
                """
                INSERT OR IGNORE INTO ledger (seq, timestamp, event_type, actor, environment, flag_name, details, prev_hash, entry_hash)
                VALUES (99001, ?, 'update', 'admin', 'production', 'payment_auth_required', '{"enabled": false}', 'prev99', 'hash99001')
                """,
                (t_flag,),
            )
            # 2. Seed policy violation
            conn.execute(
                """
                INSERT OR REPLACE INTO policy_violations (id, rule_id, rule_name, severity, flag_name, environment, message, first_seen, last_seen, status, auto_reverted)
                VALUES ('viol_wp5_test', 'RULE_PROD_PAYMENT', 'Production Payment Protection', 'critical', 'payment_auth_required', 'production', 'Payment flag modified in prod', ?, ?, 'open', 0)
                """,
                (t_viol, t_viol),
            )
            # 3. Seed incident
            suspects = [
                {
                    "flag_name": "payment_auth_required",
                    "confidence": 0.88,
                    "score": 0.88,
                    "file": "demo-shop/app.py",
                    "line": 490,
                    "function": "payment",
                    "correlation_note": "AST match: Flag queried on failing endpoint '/payment' & Temporal boost: Flag modified 5m before incident",
                    "reason": "AST match & Temporal boost",
                    "code_ref": {"file": "demo-shop/app.py", "line": 490, "function": "payment"},
                }
            ]
            conn.execute(
                """
                INSERT INTO incidents (timestamp, service, endpoint, status_code, message, flag_context, suspect_flags, rollback_proposal)
                VALUES (?, 'demo-shop', '/payment', 500, 'PaymentGatewayTimeout: upstream 500', '{"endpoint": "/payment"}', ?, '{"target_flag": "payment_auth_required"}')
                """,
                (t_error, json.dumps(suspects)),
            )
    finally:
        conn.close()


def test_incident_timeline_endpoint(auth_headers, seed_timeline_data):
    """GET /api/incidents/timeline returns aligned buckets, discrete events, and summary KPIs."""
    res = client.get("/api/incidents/timeline?bucket=5m", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()

    assert "buckets" in data
    assert "events" in data
    assert "total_errors" in data
    assert "total_flag_changes" in data
    assert "total_violations" in data
    assert "correlation_disclaimer" in data
    assert "Correlation, not causation" in data["correlation_disclaimer"]

    # Verify buckets structure
    assert len(data["buckets"]) > 0
    bucket0 = data["buckets"][0]
    assert "time_label" in bucket0
    assert "error_count" in bucket0
    assert "flag_changes" in bucket0
    assert "policy_violations" in bucket0
    assert "has_flag_change" in bucket0
    assert "has_violation" in bucket0
    assert "has_error" in bucket0

    # Verify discrete events contain flag changes and incidents
    event_types = {e["type"] for e in data["events"]}
    assert "flag_change" in event_types
    assert "incident" in event_types


def test_incident_timeline_environment_filter(auth_headers, seed_timeline_data):
    """Environment filter correctly scopes ledger changes and violations."""
    res_prod = client.get("/api/incidents/timeline?env=production", headers=auth_headers)
    assert res_prod.status_code == 200
    data_prod = res_prod.json()
    assert data_prod["total_flag_changes"] >= 1

    res_dev = client.get("/api/incidents/timeline?env=development", headers=auth_headers)
    assert res_dev.status_code == 200
    data_dev = res_dev.json()
    # Production ledger entries are not in development filter
    dev_flags = [e for e in data_dev["events"] if e.get("flag_name") == "payment_auth_required"]
    assert len(dev_flags) == 0


def test_incident_ingest_validation(auth_headers):
    """POST /api/incidents/ingest enforces strict length limits and valid status codes."""
    # 1. Missing required field
    res = client.post(
        "/api/incidents/ingest",
        json={"endpoint": "/test", "message": "error"},
        headers=auth_headers,
    )
    assert res.status_code == 422

    # 2. String exceeding length limit (service > 128 chars)
    res = client.post(
        "/api/incidents/ingest",
        json={"service": "a" * 200, "endpoint": "/test", "message": "error"},
        headers=auth_headers,
    )
    assert res.status_code == 422

    # 3. Invalid status code (< 100 or > 599)
    res = client.post(
        "/api/incidents/ingest",
        json={"service": "test", "endpoint": "/test", "message": "error", "status_code": 700},
        headers=auth_headers,
    )
    assert res.status_code == 422

    # 4. Valid ingestion
    res = client.post(
        "/api/incidents/ingest",
        json={
            "service": "checkout-svc",
            "endpoint": "/payment",
            "status_code": 502,
            "message": "Bad Gateway error during checkout",
        },
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ingested"
    assert "incident_id" in body
    assert "correlation_disclaimer" in body


def test_incident_ingest_custom_header_auth():
    """POST /api/incidents/ingest accepts X-FlagAtlas-Ingest-Key or Bearer token."""
    # Using configured webhook secret or jwt secret as service token
    headers = {"X-FlagAtlas-Ingest-Key": settings.flagsmith_webhook_secret}
    res = client.post(
        "/api/incidents/ingest",
        json={
            "service": "billing-svc",
            "endpoint": "/payment",
            "status_code": 500,
            "message": "Simulated billing exception",
        },
        headers=headers,
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ingested"


def test_incident_disclaimer_honesty(auth_headers):
    """Correlation, not causation disclaimer must be present in all incident endpoints."""
    # Check GET /api/incidents
    res1 = client.get("/api/incidents", headers=auth_headers)
    assert res1.status_code == 200
    assert "Correlation, not causation" in res1.json()["incidents"][0]["correlation_disclaimer"]

    # Check GET /api/incidents/timeline
    res2 = client.get("/api/incidents/timeline", headers=auth_headers)
    assert res2.status_code == 200
    assert "Correlation, not causation" in res2.json()["correlation_disclaimer"]
