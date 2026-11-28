"""WP1 Flag Dossier Evidence-Based Rebuild Tests.

Verifies:
1. The string "RBAC" never appears in protections.
2. A flag with zero code references makes no impact claims.
3. The two absence fields (effect_when_off vs effect_when_missing_or_deleted) differ and are evidence-derived.
4. No literal "demo-shop" appears in dossier text when scan roots are different.
"""

from __future__ import annotations

import json
import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.session import get_connection
from app.main import app
from app.routers.flags import get_flag_dossier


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


def test_rbac_never_appears_in_protections(auth_client: TestClient) -> None:
    """Assertion 1: Open-source Flagsmith does not bundle proprietary RBAC; 'RBAC' must never appear in protections."""
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT name FROM flag_snapshots")
        flag_names = [r["name"] for r in cur.fetchall()]
    finally:
        conn.close()

    assert len(flag_names) > 0, "Flag inventory must not be empty"

    for name in flag_names:
        resp = auth_client.get(f"/api/flags/{name}/dossier")
        assert resp.status_code == 200
        dossier = resp.json()
        protections = dossier.get("protections", [])
        assert isinstance(protections, list)
        for p in protections:
            assert "RBAC" not in p, f"Found forbidden 'RBAC' claim in protections for flag '{name}': {p}"


def test_no_ref_flag_makes_no_impact_claims(auth_client: TestClient) -> None:
    """Assertion 2: A flag with zero code references must state 'No code references found' and make zero impact claims."""
    # Temporarily seed a phantom flag with zero code references
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots (feature_id, name, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    99991,
                    "phantom_unreferenced_flag",
                    "A test flag with no AST references in target applications.",
                    0,
                    json.dumps(["test-team"]),
                    json.dumps(["experimental"]),
                    json.dumps({"development": {"enabled": False, "value": None}}),
                ),
            )
    finally:
        conn.close()

    try:
        resp = auth_client.get("/api/flags/phantom_unreferenced_flag/dossier")
        assert resp.status_code == 200
        dossier = resp.json()

        assert dossier["what_it_protects"] == "No code references found"
        assert dossier["effect_when_off"] == "No code references found"
        assert dossier["effect_when_missing_or_deleted"] == "No code references found"
        assert "no code references found" in dossier["why"].lower()
        assert len(dossier["code_references"]) == 0
        assert len(dossier["where"]["files"]) == 0
        assert len(dossier["where"]["endpoints"]) == 0
    finally:
        conn = get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM flag_snapshots WHERE feature_id = 99991")
        finally:
            conn.close()


def test_absence_fields_differ_and_are_evidence_derived(auth_client: TestClient) -> None:
    """Assertion 3: The two absence fields (effect_when_off vs effect_when_missing_or_deleted) differ and derive from real AST and policy evidence."""
    # Test with checkout_banner_experiment which is in snapshots and has static default "control_banner" in demo-shop/app.py
    resp = auth_client.get("/api/flags/checkout_banner_experiment/dossier")
    assert resp.status_code == 200
    dossier = resp.json()

    assert "effect_when_off" in dossier
    assert "effect_when_missing_or_deleted" in dossier
    assert dossier["effect_when_off"] != dossier["effect_when_missing_or_deleted"]
    # Verify fallback default captured from AST call
    assert "control_banner" in dossier["effect_when_missing_or_deleted"]

    # Also test with seeded new_checkout_flow to test policy constraints and downstream dependencies
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots (feature_id, name, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    99993,
                    "new_checkout_flow",
                    "New cart checkout flow and payment gateway routing.",
                    0,
                    json.dumps(["checkout-team"]),
                    json.dumps(["checkout"]),
                    json.dumps({"production": {"enabled": True, "value": None}}),
                ),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots (feature_id, name, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    99994,
                    "promo_discount_engine",
                    "Promotional discount voucher application engine.",
                    0,
                    json.dumps(["marketing-team"]),
                    json.dumps(["checkout"]),
                    json.dumps({"production": {"enabled": True, "value": None}}),
                ),
            )
    finally:
        conn.close()

    try:
        resp2 = auth_client.get("/api/flags/new_checkout_flow/dossier")
        assert resp2.status_code == 200
        dossier2 = resp2.json()

        assert dossier2["effect_when_off"] != dossier2["effect_when_missing_or_deleted"]
        # Dependents and policy constraints reflected in effect_when_off
        assert "promo_discount_engine" in dossier2["effect_when_off"] or "checkout" in dossier2["effect_when_off"].lower()
        # Missing/deleted behavior
        assert "default not statically visible" in dossier2["effect_when_missing_or_deleted"] or "fallback" in dossier2["effect_when_missing_or_deleted"].lower()
    finally:
        conn = get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM flag_snapshots WHERE feature_id IN (99993, 99994)")
        finally:
            conn.close()


def test_no_literal_demo_shop_when_scan_roots_differ(auth_client: TestClient) -> None:
    """Assertion 4: No literal 'demo-shop' appears in dossier text when scan roots are different."""
    mock_scan_data = {
        "flag_refs": {
            "custom_service_flag": [
                {
                    "file": "payment_service/main.py",
                    "line": 42,
                    "function": "process_charge",
                    "route": "/api/v1/charge",
                    "call_type": "is_feature_enabled",
                    "default_value": None,
                }
            ]
        },
        "endpoints": [
            {
                "path": "/api/v1/charge",
                "function": "process_charge",
                "file": "payment_service/main.py",
                "guards": ["custom_service_flag"],
            }
        ],
        "exposure_map": {},
        "scanned_files": ["payment_service/main.py"],
    }

    # Seed flag in snapshot table
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots (feature_id, name, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    99992,
                    "custom_service_flag",
                    "Service flag guarding external payment charge pipeline.",
                    1,
                    json.dumps(["billing-team"]),
                    json.dumps(["payments"]),
                    json.dumps({"production": {"enabled": True, "value": None}}),
                ),
            )
    finally:
        conn.close()

    try:
        with patch("app.routers.flags.get_scan_roots", return_value=[("payment_service", "/nonexistent/payment_service")]), \
             patch("app.routers.flags.get_code_scan", return_value=mock_scan_data):

            resp = auth_client.get("/api/flags/custom_service_flag/dossier")
            assert resp.status_code == 200
            dossier = resp.json()

            # Verify no literal "demo-shop" anywhere in the synthesized text
            assert "demo-shop" not in dossier["what_it_protects"]
            assert "demo-shop" not in dossier["why"]
            assert "demo-shop" not in dossier["effect_when_off"]
            assert "demo-shop" not in dossier["effect_when_missing_or_deleted"]

            # Verify the custom root is properly cited
            assert "payment_service" in dossier["what_it_protects"]
            assert "payment_service" in dossier["why"]
    finally:
        conn = get_connection()
        try:
            with conn:
                conn.execute("DELETE FROM flag_snapshots WHERE feature_id = 99992")
        finally:
            conn.close()
