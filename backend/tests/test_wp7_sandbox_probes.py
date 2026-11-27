"""Unit Tests for WP7: Dynamic Sandbox Probes from Scanner Data."""

from unittest.mock import patch

import pytest
from fastapi import HTTPException

from app.sandbox.runner import _get_scanner_probes, run_sandbox_test


def test_get_scanner_probes_derives_critical_categories():
    """_get_scanner_probes extracts admin, payment, and auth endpoints from scanner output."""
    mock_scan = {
        "endpoints": [
            {"path": "/admin/dashboard", "method": "GET", "category": "admin", "guards": []},
            {"path": "/checkout/charge", "method": "POST", "category": "payment", "guards": ["charge_guard"]},
            {"path": "/auth/token", "method": "POST", "category": "auth", "guards": []},
            {"path": "/public/home", "method": "GET", "category": "general", "guards": []},
        ]
    }
    with patch("app.scanner.code_scanner.get_code_scan", return_value=mock_scan):
        probes = _get_scanner_probes()
        paths = [p["path"] for p in probes]
        assert "/admin/dashboard" in paths
        assert "/checkout/charge" in paths
        assert "/auth/token" in paths
        assert "/public/home" not in paths  # General category excluded from security misuse probes


def test_sample_app_endpoints_probed_without_code_changes(monkeypatch):
    """Scanner-derived probes against sample_app identify /api/v1/billing without manual configuration."""
    from app.scanner.code_scanner import scan_codebase

    monkeypatch.setenv("FLAGATLAS_SCAN_ROOTS", "backend/tests/fixtures/sample_app")
    sample_scan = scan_codebase()

    with patch("app.scanner.code_scanner.get_code_scan", return_value=sample_scan):
        probes = _get_scanner_probes()
        paths = [p["path"] for p in probes]
        assert "/api/v1/billing" in paths
        billing_probe = next(p for p in probes if p["path"] == "/api/v1/billing")
        assert billing_probe["category"] == "payment"
        assert billing_probe["method"] == "POST"


def test_sandbox_misuse_test_runs_generated_probes():
    """run_sandbox_test executes generated probes and formats findings."""
    with patch("app.sandbox.runner._safe_fetch") as mock_fetch:
        # Mock responses: /admin/stats returns 200 (vulnerable), /payment returns 401 (guarded)
        def mock_fetch_handler(url, headers=None, data=None):
            if "admin" in url:
                return (200, "admin body")
            return (401, "unauthorized")

        mock_fetch.side_effect = mock_fetch_handler

        result = run_sandbox_test("http://127.0.0.1:8200", "misuse")
        assert result["status"] == "completed"
        assert result["test_type"] == "misuse"
        assert "probes" in result
        assert result["probes_count"] > 0
        assert "findings" in result

        findings_map = {f["endpoint"]: f for f in result["findings"]}
        # Verify findings format
        for ep, f in findings_map.items():
            assert "severity" in f
            assert "flaw" in f
            assert "detail" in f
            assert "status_code" in f


def test_sandbox_localhost_security_boundary():
    """run_sandbox_test rejects non-localhost targets with HTTP 400."""
    with pytest.raises(HTTPException) as exc_info:
        run_sandbox_test("https://external-target.com", "misuse")
    assert exc_info.value.status_code == 400
    assert "localhost" in exc_info.value.detail.lower()
