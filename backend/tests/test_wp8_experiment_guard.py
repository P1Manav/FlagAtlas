"""Tests for WP8: Experiment Guard Analyzer, Rules EXP001-EXP005, and API."""

from __future__ import annotations

import os
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.analyzers.experiment_analyzer import analyze_experiments
from app.config import settings
from app.main import app
from app.self_flags import set_self_flag_state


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


def test_rule_exp001_weight_sum_invalid() -> None:
    """Rule EXP001 detects variant weights that do not sum to 100%."""
    res = analyze_experiments()
    broken = next((e for e in res["experiments"] if e["flag_name"] == "checkout_banner_experiment"), None)
    assert broken is not None, "checkout_banner_experiment missing from analysis"

    rule_finding = next((f for f in broken["findings"] if f["rule_id"] == "EXP001_WEIGHT_SUM"), None)
    assert rule_finding is not None
    assert rule_finding["severity"] == "HIGH"
    assert "80.0%" in rule_finding["evidence"] or "leaves an unallocated delta" in rule_finding["evidence"]
    assert broken["status"] == "misconfigured"


def test_rule_exp002_critical_multivariate_in_prod() -> None:
    """Rule EXP002 detects critical flags running multivariate experiments in production."""
    res = analyze_experiments()
    broken = next((e for e in res["experiments"] if e["flag_name"] == "checkout_banner_experiment"), None)
    assert broken is not None

    rule_finding = next((f for f in broken["findings"] if f["rule_id"] == "EXP002_CRITICAL_PROD"), None)
    assert rule_finding is not None
    assert rule_finding["severity"] == "CRITICAL"
    assert "payment" in rule_finding["evidence"]


def test_rule_exp003_sensitive_targeting() -> None:
    """Rule EXP003 detects sensitive traits (salary, health, ssn) in experiment targeting."""
    res = analyze_experiments()
    broken = next((e for e in res["experiments"] if e["flag_name"] == "checkout_banner_experiment"), None)
    assert broken is not None

    rule_finding = next((f for f in broken["findings"] if f["rule_id"] == "EXP003_SENSITIVE_TRAITS"), None)
    assert rule_finding is not None
    assert rule_finding["severity"] == "HIGH"
    assert "salary" in rule_finding["evidence"]


def test_rule_exp004_variant_value_leak() -> None:
    """Rule EXP004 detects unmasked secrets and internal staging URLs in variant values."""
    res = analyze_experiments()
    broken = next((e for e in res["experiments"] if e["flag_name"] == "checkout_banner_experiment"), None)
    assert broken is not None

    rule_finding = next((f for f in broken["findings"] if f["rule_id"] == "EXP004_VARIANT_LEAK"), None)
    assert rule_finding is not None
    assert rule_finding["severity"] == "CRITICAL"
    assert "internal" in rule_finding["evidence"].lower() or "secret" in rule_finding["evidence"].lower()


def test_rule_exp005_stale_experiment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Rule EXP005 detects stale experiments unchanged for > 30 days with unequal splits."""
    monkeypatch.setattr(
        "app.analyzers.experiment_analyzer.load_experiment_rules_config",
        lambda: {"sensitive_traits": [], "critical_tags": [], "stale_experiment_days": 0},
    )
    res = analyze_experiments()
    broken = next((e for e in res["experiments"] if e["flag_name"] == "checkout_banner_experiment"), None)
    assert broken is not None

    rule_finding = next((f for f in broken["findings"] if f["rule_id"] == "EXP005_STALE_EXPERIMENT"), None)
    assert rule_finding is not None
    assert rule_finding["severity"] == "MEDIUM"


def test_clean_experiment_passes_all_rules() -> None:
    """A well-configured 50/50 experiment without leaks passes cleanly with status 'healthy'."""
    res = analyze_experiments()
    clean = next((e for e in res["experiments"] if e["flag_name"] == "checkout_button_color"), None)
    assert clean is not None, "checkout_button_color missing from analysis"
    assert clean["status"] == "healthy"
    assert len(clean["findings"]) == 0
    assert clean["risk_score"] == 0
    assert clean["total_weight"] == 100.0


def test_api_experiments_endpoint(auth_client: TestClient) -> None:
    """Endpoint GET /api/experiments returns structured experiment findings and respects self-flags."""
    # 1. Successful fetch with self-flag enabled
    set_self_flag_state("flagatlas_experiment_guard", True)
    resp = auth_client.get("/api/experiments")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert "experiments" in data
    assert "summary" in data
    assert data["summary"]["total_experiments"] >= 2
    assert data["summary"]["misconfigured_weights_count"] >= 1

    # 2. Disabled self-flag returns 403 Forbidden
    set_self_flag_state("flagatlas_experiment_guard", False)
    resp_blocked = auth_client.get("/api/experiments")
    assert resp_blocked.status_code == 403

    # Reset self-flag
    set_self_flag_state("flagatlas_experiment_guard", True)
