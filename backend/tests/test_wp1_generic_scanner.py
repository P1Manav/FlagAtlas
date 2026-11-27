"""Tests for WP1: Generic Code Scanner, AST Tracing, and Golden Scan Parity."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app.config import WORKSPACE_ROOT
from app.scanner.code_scanner import get_code_scan, load_scanner_config


def test_scanner_against_golden() -> None:
    """The new scanner must reproduce every flag reference in golden_demo_shop_scan.json (superset allowed)."""
    # Force scanning demo-shop
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
    golden_path = WORKSPACE_ROOT / "backend" / "tests" / "fixtures" / "golden_demo_shop_scan.json"
    assert golden_path.exists(), "Golden demo-shop scan fixture missing"

    with open(golden_path, "r", encoding="utf-8") as f:
        golden = json.load(f)

    current = get_code_scan(force_refresh=True)

    # 1. Check all flags from golden exist in current
    for flag_name, g_refs in golden["flag_refs"].items():
        assert flag_name in current["flag_refs"], f"Flag '{flag_name}' missing from current scan"
        c_refs = current["flag_refs"][flag_name]
        c_tuples = {(r["file"], r["line"]) for r in c_refs}

        # Check every file:line reference is present
        for gr in g_refs:
            expected = (gr["file"], gr["line"])
            assert expected in c_tuples, f"Missing reference for flag '{flag_name}' at {expected}"

    # 2. Check endpoints from golden exist in current
    g_endpoints = {(e["method"], e["path"]) for e in golden["endpoints"]}
    c_endpoints = {(e["method"], e["path"]) for e in current["endpoints"]}
    for ep in g_endpoints:
        assert ep in c_endpoints, f"Endpoint {ep} missing from current scan"


def test_sample_app_scanner() -> None:
    """The scanner must work on an arbitrary, non-demo sample app without static dictionaries."""
    sample_app_dir = WORKSPACE_ROOT / "backend" / "tests" / "fixtures" / "sample_app"
    assert sample_app_dir.exists(), "Sample app fixture directory missing"

    os.environ["FLAGATLAS_SCAN_ROOTS"] = "backend/tests/fixtures/sample_app"
    try:
        scan = get_code_scan(force_refresh=True)

        # 1. Discovered flags across Python AST, JS, and HTML templates
        expected_flags = {
            "billing_killswitch",
            "metrics_dashboard_v2",
            "dashboard_refresh_rate",
            "beta_tester_mode",
            "dark_theme",
            "client_welcome_banner",
        }
        for ef in expected_flags:
            assert ef in scan["flag_refs"], f"Sample app flag '{ef}' not discovered by scanner"

        # 2. Guard detection in sample app
        ep_map = {e["path"]: e for e in scan["endpoints"]}
        assert "/api/v1/billing" in ep_map
        billing_ep = ep_map["/api/v1/billing"]
        assert "billing_killswitch" in billing_ep["guards"]
        assert billing_ep["category"] == "payment"
        assert billing_ep["is_critical"] is True

        # 3. Dynamic template variable tracing (no hardcoded dictionary)
        assert "feature_metrics" in scan["derived_template_vars"]
        assert scan["derived_template_vars"]["feature_metrics"] == "metrics_dashboard_v2"
        tpl_refs = [
            r for r in scan["flag_refs"]["metrics_dashboard_v2"]
            if r["file"].endswith("dashboard.html")
        ]
        assert len(tpl_refs) >= 1, "Template reference for metrics_dashboard_v2 not found"

        # 4. JS client flag detection
        js_refs = [
            r for r in scan["flag_refs"]["dark_theme"]
            if r["file"].endswith("client.js")
        ]
        assert len(js_refs) >= 1, "JS client reference for dark_theme not found"
    finally:
        os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
        get_code_scan(force_refresh=True)


def test_scanner_config_loading() -> None:
    """Configuration must load from policies/scanner.yaml or defaults."""
    cfg = load_scanner_config()
    assert "is_feature_enabled" in cfg["sdk_calls"]
    assert "hasFeature" in cfg["js_patterns"]
    assert "admin" in cfg["endpoint_categories"]
    assert "payment" in cfg["critical_categories"]


def test_guard_detection_details() -> None:
    """Guard detection must accurately classify guard vs ui-only flags on demo-shop."""
    os.environ["FLAGATLAS_SCAN_ROOTS"] = "demo-shop"
    scan = get_code_scan(force_refresh=True)
    ep_map = {f"{e['method']}:{e['path']}": e for e in scan["endpoints"]}

    # /admin (GET) guards admin_panel_ui
    admin_get = ep_map.get("GET:/admin")
    assert admin_get is not None
    assert "admin_panel_ui" in admin_get["guards"]

    # /api/admin/stats (GET) guards admin_api_guard
    stats_get = ep_map.get("GET:/api/admin/stats")
    assert stats_get is not None
    assert "admin_api_guard" in stats_get["guards"]

    # /payment (POST) guards payment_auth_required while debug_mode is ui_only
    payment_post = ep_map.get("POST:/payment")
    assert payment_post is not None
    assert "payment_auth_required" in payment_post["guards"]
    assert "debug_mode" in payment_post["ui_only_flags"]
