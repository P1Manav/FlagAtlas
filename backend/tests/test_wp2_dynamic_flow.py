"""Tests for WP2: Dynamic Flow Routes Derived from Code Scanner and Live States."""

from __future__ import annotations

import json
import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.db.session import get_connection, init_db
from app.main import app
from app.routers.flow import build_dynamic_flow_graph, compute_route_states
from app.scanner.code_scanner import get_code_scan
from scripts.seed import DEMOSHOP_FLAGS


@pytest.fixture
def auth_client() -> TestClient:
    client = TestClient(app)
    username = os.environ.get("FLAGATLAS_ADMIN_USERNAME") or settings.flagatlas_admin_username
    password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD") or settings.flagatlas_admin_password
    resp = client.post("/api/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, f"Login failed: {resp.text}"
    token = resp.json()["token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture
def seed_flow_snapshots() -> Any:
    """Self-contained fixture: seeds SQLite flag_snapshots with canonical demo-shop flags and resets after."""
    init_db()
    conn = get_connection()
    inserted_ids: list[int] = []
    try:
        cur = conn.cursor()
        for idx, flag in enumerate(DEMOSHOP_FLAGS, start=91000):
            fname = flag["name"]
            envs_map = flag.get("envs", {})
            states_dict = {
                "production": {
                    "enabled": envs_map.get("production", flag.get("default_enabled", False)),
                    "value": flag.get("initial_value", ""),
                },
                "Production": {
                    "enabled": envs_map.get("production", flag.get("default_enabled", False)),
                    "value": flag.get("initial_value", ""),
                },
                "staging": {
                    "enabled": envs_map.get("staging", flag.get("default_enabled", False)),
                    "value": flag.get("initial_value", ""),
                },
                "development": {
                    "enabled": envs_map.get("development", flag.get("default_enabled", False)),
                    "value": flag.get("initial_value", ""),
                },
            }
            cur.execute(
                """
                INSERT OR REPLACE INTO flag_snapshots
                (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    idx,
                    fname,
                    1,
                    flag.get("description", ""),
                    1 if flag.get("is_server_key_only") else 0,
                    json.dumps(["test@flagatlas.example.invalid"]),
                    json.dumps(flag.get("tags", [])),
                    json.dumps(states_dict),
                    "2026-11-28T00:00:00Z",
                ),
            )
            inserted_ids.append(idx)
        conn.commit()
    finally:
        conn.close()

    yield

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            f"DELETE FROM flag_snapshots WHERE feature_id IN ({','.join('?' for _ in inserted_ids)})",
            inserted_ids,
        )
        conn.commit()
    finally:
        conn.close()


def test_demoshop_flow_graph_contains_canonical_routes() -> None:
    """On demo-shop, the graph contains at least the 8 routes previously hardcoded with valid edges."""
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
    get_code_scan(force_refresh=True)

    nodes, edges = build_dynamic_flow_graph()
    node_ids = {n["id"] for n in nodes}

    # Must contain at least the 8 routes previously hardcoded
    canonical_8 = {
        "entry",
        "login",
        "products",
        "checkout_old",
        "checkout_new",
        "payment",
        "admin_ui",
        "admin_stats",
    }
    for c in canonical_8:
        assert c in node_ids, f"Canonical node '{c}' missing from derived flow graph"

    # Verify meaningful edges exist connecting storefront -> products -> checkouts -> payment
    edge_pairs = {(e["source"], e["target"]) for e in edges}
    assert ("products", "checkout_new") in edge_pairs or ("entry", "products") in edge_pairs
    assert ("checkout_new", "payment") in edge_pairs or ("checkout_old", "payment") in edge_pairs


def test_demoshop_reachability_and_vulnerability_propagation(seed_flow_snapshots: Any) -> None:
    """Route statuses reflect guard toggles, reachability propagation, and UI-hidden API-open states."""
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
    get_code_scan(force_refresh=True)

    # 1. When payment auth is disabled, payment is vulnerable
    states_vuln = compute_route_states(
        env_name="production",
        overrides={"payment_auth_required": False, "new_checkout_flow": True},
    )
    assert states_vuln["payment"] == "vulnerable"

    # 2. When both checkout pathways are blocked, payment becomes unreachable
    states_unreachable = compute_route_states(
        env_name="production",
        overrides={
            "new_checkout_flow": False,
            "legacy_checkout_bypass": False,
            "payment_auth_required": True,
        },
    )
    assert states_unreachable["checkout_new"] == "blocked"
    assert states_unreachable["payment"] == "unreachable"


def test_sample_app_flow_graph_zero_demoshop_names() -> None:
    """Pointing the scanner at sample_app produces a flow graph containing sample_app's routes and states, with zero demo-shop node names."""
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "backend/tests/fixtures/sample_app"
    try:
        get_code_scan(force_refresh=True)
        nodes, edges = build_dynamic_flow_graph()
        node_ids = {n["id"] for n in nodes}
        routes = {n["route"] for n in nodes}

        # Must contain sample_app routes
        assert "/api/v1/billing" in routes
        assert "/dashboard" in routes
        assert "/public/info" in routes

        # Must have zero demo-shop node names
        demoshop_exclusive_ids = {
            "checkout_old",
            "checkout_new",
            "admin_ui",
            "admin_stats",
            "products",
        }
        for d_id in demoshop_exclusive_ids:
            assert d_id not in node_ids, f"Demo-shop node '{d_id}' unexpectedly leaked into sample_app flow graph"

        # Check simulation with overrides on sample_app
        states = compute_route_states(
            env_name="production",
            overrides={"billing_killswitch": True},
        )
        billing_node_id = next(n["id"] for n in nodes if n["route"] == "/api/v1/billing")
        assert states[billing_node_id] in ("active", "blocked", "vulnerable")
    finally:
        os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
        get_code_scan(force_refresh=True)


def test_api_flow_simulate_endpoint(auth_client: TestClient, seed_flow_snapshots: Any) -> None:
    """API endpoint /api/flow/simulate accepts flag overrides and returns dynamic graph with simulated statuses."""
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
    get_code_scan(force_refresh=True)

    resp = auth_client.post(
        "/api/flow/simulate",
        json={
            "environment": "production",
            "overrides": {"new_checkout_flow": False, "legacy_checkout_bypass": False},
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "nodes" in data
    assert "edges" in data
    assert "statuses" in data
    assert data["statuses"]["checkout_new"] == "blocked"
    assert data["statuses"]["payment"] == "unreachable"
