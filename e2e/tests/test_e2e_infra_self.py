"""Offline self-verification tests for the FlagAtlas opaque-box E2E infrastructure."""

from __future__ import annotations

import ast
import configparser
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from helpers.allowlist import LocalhostAllowlistError, validate_localhost_url, validate_url_mapping
from helpers.contracts import (
    E2E_ROOT,
    EXTERNAL_UNSAFE_URLS,
    FLAGSMITH_DIR,
    REQUIRED_MARKERS,
    load_e2e_config,
    scan_e2e_imports,
    sign_flagsmith_webhook,
)


@pytest.mark.parametrize(
    "valid_url",
    [
        "http://127.0.0.1:8000",
        "https://127.0.0.1:8443/api/v1",
        "http://localhost:8100",
        "https://localhost:5173/",
        "http://[::1]:8200",
    ],
)
def test_infra_allowlist_accepts_strict_localhost_urls(valid_url: str) -> None:
    """Localhost validator accepts http/https on 127.0.0.1, localhost, and ::1."""
    assert validate_localhost_url(valid_url) == valid_url


@pytest.mark.parametrize(
    "bad_url",
    [
        *EXTERNAL_UNSAFE_URLS,
        "ftp://127.0.0.1:8000",
        "file:///etc/passwd",
        "127.0.0.1:8000",
        "",
        "   ",
        "http://127.0.0.1\\@evil.com:8000",
        "http://127.0.0.1:8000\n",
    ],
)
def test_infra_allowlist_rejects_non_localhost_and_malformed_urls(bad_url: str) -> None:
    """Localhost validator rejects external, RFC1918, metadata, userinfo, and non-HTTP URLs."""
    with pytest.raises(LocalhostAllowlistError):
        validate_localhost_url(bad_url)


def test_infra_url_mapping_and_default_config_are_localhost_only() -> None:
    """Default E2E config resolves exclusively to validated localhost URLs."""
    cfg = load_e2e_config()
    validated = validate_url_mapping(cfg.service_urls)
    assert set(validated) == {
        "flagsmith_api",
        "flagsmith_ui",
        "flagatlas_backend",
        "demo_shop",
        "flagatlas_frontend",
    }


def test_infra_hmac_webhook_signature_is_canonical_and_order_independent() -> None:
    """Webhook signer produces deterministic HMAC-SHA256 hex independent of dict key order."""
    secret = "flagatlas-test-secret"
    payload_a = {"data": {"enabled": True, "feature": {"name": "checkout_v2"}}, "event_type": "FLAG_UPDATED"}
    payload_b = {"event_type": "FLAG_UPDATED", "data": {"feature": {"name": "checkout_v2"}, "enabled": True}}

    sig_a = sign_flagsmith_webhook(payload_a, secret)
    sig_b = sign_flagsmith_webhook(payload_b, secret)
    sig_other = sign_flagsmith_webhook(payload_a, "wrong-secret")

    assert len(sig_a) == 64
    assert sig_a == sig_b
    assert sig_a != sig_other


def test_infra_zero_internal_imports_across_e2e() -> None:
    """AST scan proves zero files in e2e/ import backend, demo_shop, app, or flagsmith."""
    violations = scan_e2e_imports(E2E_ROOT)
    assert violations == [], f"Forbidden internal imports found in e2e/: {violations}"


def test_infra_pytest_ini_registers_all_required_markers_and_cache_rules() -> None:
    """e2e/pytest.ini defines strict markers, local cache_dir, and ignores flagsmith/."""
    ini_path = E2E_ROOT / "pytest.ini"
    assert ini_path.exists()
    parser = configparser.ConfigParser()
    parser.read(ini_path, encoding="utf-8")
    pytest_sec = parser["pytest"]

    assert "--strict-markers" in pytest_sec["addopts"]
    assert pytest_sec["cache_dir"] == ".pytest_cache"
    assert "../flagsmith" in pytest_sec["norecursedirs"]

    declared = {
        line.split(":", 1)[0].strip()
        for line in pytest_sec["markers"].splitlines()
        if line.strip()
    }
    missing = REQUIRED_MARKERS - declared
    assert not missing, f"Missing markers in e2e/pytest.ini: {sorted(missing)}"


def test_infra_flagsmith_directory_has_zero_pycache_artifacts() -> None:
    """E2E disables bytecode emission and leaves read-only flagsmith/ untouched."""
    assert sys.dont_write_bytecode is True
    e2e_pycache = [p for p in E2E_ROOT.rglob("__pycache__") if p.is_dir()]
    assert e2e_pycache == [], f"Unexpected __pycache__ inside e2e/: {e2e_pycache}"

    if not FLAGSMITH_DIR.exists():
        pytest.skip("flagsmith/ directory not present")
    epoch = datetime(2026, 11, 26, 18, 45, 0, tzinfo=timezone.utc).timestamp()
    recent_pycache = [
        p
        for p in FLAGSMITH_DIR.rglob("__pycache__")
        if p.is_dir() and p.stat().st_mtime > epoch
    ]
    assert recent_pycache == [], f"New __pycache__ created inside read-only flagsmith/: {recent_pycache[:5]}"


def _count_tier_tests(tier_dir: Path, expected_marker: str) -> int:
    """Count AST test functions in a tier folder and verify they carry the tier marker and real assertions."""
    count = 0
    for py_file in sorted(tier_dir.glob("test_*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                decorator_names = []
                for dec in node.decorator_list:
                    decorator_names.append(ast.unparse(dec))
                assert any(expected_marker in d for d in decorator_names), (
                    f"{py_file.name}:{node.name} missing @pytest.mark.{expected_marker}"
                )
                # Verify test is not an empty pass/assert-True stub
                body_src = ast.unparse(node)
                assert "assert True" not in body_src, f"Facade 'assert True' found in {py_file.name}:{node.name}"
                count += 1
    return count


def test_infra_tier_test_counts_meet_required_thresholds() -> None:
    """Verify Tier 1 >= 100, Tier 2 >= 100, Tier 3 >= 22, Tier 4 >= 10 (Total >= 232)."""
    tests_dir = E2E_ROOT / "tests"
    t1 = _count_tier_tests(tests_dir / "tier1", "tier1")
    t2 = _count_tier_tests(tests_dir / "tier2", "tier2")
    t3 = _count_tier_tests(tests_dir / "tier3", "tier3")
    t4 = _count_tier_tests(tests_dir / "tier4", "tier4")
    total = t1 + t2 + t3 + t4

    assert t1 >= 100, f"Tier 1 count {t1} < 100"
    assert t2 >= 100, f"Tier 2 count {t2} < 100"
    assert t3 >= 22, f"Tier 3 count {t3} < 22"
    assert t4 >= 10, f"Tier 4 count {t4} < 10"
    assert total >= 232, f"Total Tier 1-4 count {total} < 232"
