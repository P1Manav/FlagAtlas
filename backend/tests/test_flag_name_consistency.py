"""Startup and self-check test: verifies flag name consistency across seed, policies, and backend."""

import re
from pathlib import Path
import pytest
import yaml

from app.config import WORKSPACE_ROOT
from scripts.seed import DEMOSHOP_FLAGS, SELF_FLAGS

SEED_FLAG_NAMES = {f["name"] for f in DEMOSHOP_FLAGS} | {f["name"] for f in SELF_FLAGS}


def test_seed_flag_inventory_has_required_canonical_flags() -> None:
    """Ensure canonical flags required by policies and gatekeeper are present in seed."""
    required = {
        "payment_auth_required",
        "new_checkout_flow",
        "promo_discount_engine",
        "debug_mode",
        "admin_panel_ui",
        "admin_api_guard",
        "legacy_checkout_bypass",
        "order_ledger_v2_migration",
        "unapplied_db_schema_gate",
    }
    missing = required - SEED_FLAG_NAMES
    assert missing == set(), f"Seeded flags are missing required flags: {missing}"


def test_policy_yaml_references_only_known_flags() -> None:
    """Every flag referenced in policies/default.yaml must exist in the seeded inventory."""
    policy_path = WORKSPACE_ROOT / "policies" / "default.yaml"
    assert policy_path.exists(), "policies/default.yaml missing"
    data = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}

    policy_flags = set()
    for rule in data.get("rules", []):
        if "flag" in rule:
            policy_flags.add(rule["flag"])
        if "requires" in rule:
            policy_flags.add(rule["requires"])
        if "flags" in rule:
            policy_flags.update(rule["flags"])
        if "ui_flag" in rule:
            policy_flags.add(rule["ui_flag"])
        if "api_guard_flag" in rule:
            policy_flags.add(rule["api_guard_flag"])
        if "must_be_enabled_flags" in rule:
            policy_flags.update(rule["must_be_enabled_flags"])

    unknown = policy_flags - SEED_FLAG_NAMES
    assert unknown == set(), f"Policy YAML references unknown flags not in seed: {unknown}"


def test_backend_routers_have_zero_unseeded_legacy_flag_names() -> None:
    """Verify that obsolete flag names (e.g. new_checkout_pipeline) are nowhere in backend code."""
    obsolete_names = ["new_checkout_pipeline"]
    backend_dir = WORKSPACE_ROOT / "backend" / "app"

    found_violations = []
    for py_file in backend_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        for bad in obsolete_names:
            if bad in content:
                found_violations.append(f"{py_file.name}: contains obsolete flag '{bad}'")

    assert found_violations == [], f"Found obsolete flag names in backend: {found_violations}"
