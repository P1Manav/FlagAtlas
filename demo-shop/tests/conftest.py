"""Pytest fixtures for DemoShop unit tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

DEMO_SHOP_DIR = Path(__file__).resolve().parent.parent
if str(DEMO_SHOP_DIR) not in sys.path:
    sys.path.insert(0, str(DEMO_SHOP_DIR))

import importlib.util
spec = importlib.util.spec_from_file_location("demo_shop_app", DEMO_SHOP_DIR / "app.py")
demo_app = importlib.util.module_from_spec(spec)
sys.modules["demo_shop_app"] = demo_app
spec.loader.exec_module(demo_app)
from flag_client import flag_client  # noqa: E402


DEFAULT_TEST_FLAGS = {
    "payment_auth_required": {"enabled": True, "feature_state_value": "strict", "is_server_key_only": True},
    "legacy_checkout_bypass": {"enabled": False, "feature_state_value": "false", "is_server_key_only": False},
    "debug_mode": {"enabled": False, "feature_state_value": '{"verbose_errors": false}', "is_server_key_only": False},
    "admin_panel_ui": {"enabled": False, "feature_state_value": "hidden", "is_server_key_only": False},
    "admin_api_guard": {"enabled": False, "feature_state_value": "enforce", "is_server_key_only": True},
    "new_checkout_flow": {"enabled": True, "feature_state_value": "v2", "is_server_key_only": False},
    "promo_discount_engine": {"enabled": True, "feature_state_value": "10_pct", "is_server_key_only": False},
    "checkout_banner_experiment": {"enabled": True, "feature_state_value": "trust_badge_v1", "is_server_key_only": False},
    "rate_limit_rpm": {"enabled": True, "feature_state_value": "60", "is_server_key_only": True},
    "vip_pricing_override": {"enabled": True, "feature_state_value": "vip_30_off", "is_server_key_only": False},
    "credit_check_gate": {"enabled": True, "feature_state_value": "enabled", "is_server_key_only": True},
    "guest_checkout_enabled": {"enabled": True, "feature_state_value": "true", "is_server_key_only": False},
    "fraud_scoring_strict": {"enabled": True, "feature_state_value": "0.75", "is_server_key_only": True},
    "order_ledger_v2_migration": {"enabled": False, "feature_state_value": "{}", "is_server_key_only": True},
    "dark_mode_ui": {"enabled": True, "feature_state_value": "slate", "is_server_key_only": False},
}


@pytest.fixture()
def set_flags(monkeypatch: pytest.MonkeyPatch):
    flags_copy = {k: dict(v) for k, v in DEFAULT_TEST_FLAGS.items()}
    monkeypatch.setattr(flag_client, "_override_flags", flags_copy)
    monkeypatch.setenv("DEMO_SHOP_CLIENT_KEY", "test_client_key")
    monkeypatch.setenv("DEMO_SHOP_SERVER_KEY", "ser.test_server_key")
    demo_app.ERROR_RING_BUFFER.clear()
    demo_app.RATE_LIMIT_BUCKETS.clear()
    return flags_copy


@pytest.fixture()
def client(set_flags) -> TestClient:
    return TestClient(demo_app.app)
