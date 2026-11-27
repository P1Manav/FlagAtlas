"""Unit tests for DemoShop routes, flag evaluation, and intentional flaws."""

from __future__ import annotations


def test_health_returns_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "demo-shop"}


def test_products_renders_promo_and_mv_variant(client):
    resp = client.get("/products")
    assert resp.status_code == 200
    assert "trust_badge_v1" in resp.text
    assert "Promo Engine Active" in resp.text


def test_checkout_old_requires_auth_when_bypass_and_guest_disabled(client, set_flags):
    set_flags["legacy_checkout_bypass"]["enabled"] = False
    set_flags["guest_checkout_enabled"]["enabled"] = False
    resp = client.post("/checkout/old", data={"item_sku": "SKU-FLAG-001"})
    assert resp.status_code == 401


def test_checkout_old_allows_bypass_when_flag_enabled(client, set_flags):
    set_flags["legacy_checkout_bypass"]["enabled"] = True
    set_flags["guest_checkout_enabled"]["enabled"] = False
    resp = client.post("/checkout/old", data={"item_sku": "SKU-FLAG-001"})
    assert resp.status_code == 200
    assert "legacy_checkout_bypass=true" in resp.text


def test_checkout_new_returns_503_when_disabled(client, set_flags):
    set_flags["new_checkout_flow"]["enabled"] = False
    resp = client.get("/checkout/new")
    assert resp.status_code == 503


def test_payment_enforces_auth_when_flag_enabled(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = True
    resp = client.post("/payment", data={"amount": "25.00"})
    assert resp.status_code == 401


def test_payment_emits_error_when_auth_flag_disabled(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = False
    resp = client.post("/payment", data={"amount": "25.00"})
    assert resp.status_code == 200
    assert "Payment accepted" in resp.text

    errors = client.get("/api/errors/recent").json()["errors"]
    assert len(errors) == 1
    assert errors[0]["error_type"] == "PaymentAuthDisabledError"


def test_payment_debug_mode_leaks_diagnostics(client, set_flags):
    set_flags["debug_mode"]["enabled"] = True
    resp = client.get("/payment")
    assert resp.status_code == 200
    assert "Debug Diagnostics" in resp.text
    assert "payment_auth_required" in resp.text


def test_payment_rate_limit_enforces_429(client, set_flags):
    set_flags["rate_limit_rpm"]["feature_state_value"] = "2"
    set_flags["payment_auth_required"]["enabled"] = False
    assert client.post("/payment", data={"amount": "10.00"}).status_code == 200
    assert client.post("/payment", data={"amount": "10.00"}).status_code == 200
    assert client.post("/payment", data={"amount": "10.00"}).status_code == 429


def test_admin_ui_hidden_but_api_stats_open_flaw(client, set_flags):
    set_flags["admin_panel_ui"]["enabled"] = False
    set_flags["admin_api_guard"]["enabled"] = False

    ui_resp = client.get("/admin")
    assert ui_resp.status_code == 403

    api_resp = client.get("/api/admin/stats")
    assert api_resp.status_code == 200
    assert api_resp.json()["orders_today"] == 42

    alias_resp = client.get("/admin/stats")
    assert alias_resp.status_code == 200


def test_admin_api_guard_blocks_when_enabled(client, set_flags):
    set_flags["admin_api_guard"]["enabled"] = True
    assert client.get("/api/admin/stats").status_code == 403
    assert client.get("/admin/stats").status_code == 403


def test_client_flags_endpoint_hides_server_only_flags(client):
    resp = client.get("/api/flags/client")
    assert resp.status_code == 200
    flags = resp.json()["flags"]
    assert "dark_mode_ui" in flags
    assert "payment_auth_required" not in flags
    assert "admin_api_guard" not in flags


def test_simulate_error_records_event(client):
    resp = client.post(
        "/api/simulate-error",
        json={"error_type": "CheckoutFail", "message": "Demo failure", "route": "/checkout/new"},
    )
    assert resp.status_code == 201
    assert resp.json()["event"]["error_type"] == "CheckoutFail"
    recent = client.get("/api/errors/recent").json()["errors"]
    assert recent[0]["error_type"] == "CheckoutFail"


def test_login_accepts_form_and_json_and_sets_cookie(client, monkeypatch):
    from flag_client import flag_client

    monkeypatch.setattr(flag_client, "sync_identity_traits", lambda *args, **kwargs: None)

    form_resp = client.post(
        "/login",
        data={"user_id": "user_alice_vip", "tier": "vip"},
        follow_redirects=False,
    )
    assert form_resp.status_code == 303
    assert form_resp.cookies.get("demo_user") == "user_alice_vip"

    json_resp = client.post(
        "/login",
        json={"username": "demo_user", "email": "demo@demoshop.local", "password": "demo_password"},
    )
    assert json_resp.status_code == 200
    assert json_resp.json()["user_id"] == "demo_user"
    assert json_resp.cookies.get("demo_user") == "demo_user"


def test_login_rejects_empty_identifier_for_json_and_form(client):
    json_resp = client.post("/login", json={"username": "   ", "password": "invalid"})
    assert json_resp.status_code == 400

    form_resp = client.post("/login", data={"user_id": ""})
    assert form_resp.status_code == 400


def test_payment_rejects_zero_and_negative_amounts_for_json_and_form(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = False

    neg_json = client.post("/payment", json={"amount": -50.0, "currency": "USD"})
    assert neg_json.status_code == 422

    zero_json = client.post("/payment", json={"amount": 0, "currency": "USD"})
    assert zero_json.status_code == 422

    neg_form = client.post("/payment", data={"amount": "-10.00"})
    assert neg_form.status_code == 422

    ok_json = client.post("/payment", json={"amount": 25.00, "currency": "USD"})
    assert ok_json.status_code == 200
    assert ok_json.json()["status"] == "accepted"


def test_login_rejects_non_string_identifier_with_400(client):
    for bad_payload in (
        {"user_id": True},
        {"user_id": 123},
        {"username": ["alice"]},
        {"email": {"addr": "a@example.invalid"}},
    ):
        resp = client.post("/login", json=bad_payload)
        assert resp.status_code == 400


def test_login_whitespace_user_id_falls_back_to_username(client, monkeypatch):
    from flag_client import flag_client

    monkeypatch.setattr(flag_client, "sync_identity_traits", lambda *args, **kwargs: None)
    resp = client.post(
        "/login",
        json={"user_id": "   ", "username": "probe_fallback"},
    )
    assert resp.status_code == 200
    assert resp.json()["user_id"] == "probe_fallback"
    assert resp.cookies.get("demo_user") == "probe_fallback"


def test_login_without_tier_does_not_overwrite_existing_tier_trait(client, monkeypatch):
    from flag_client import flag_client

    sync_calls: list[tuple[str, list[dict[str, str]]]] = []
    monkeypatch.setattr(
        flag_client,
        "sync_identity_traits",
        lambda identifier, traits: sync_calls.append((identifier, traits)),
    )

    resp_no_tier = client.post("/login", json={"user_id": "user_alice_vip"})
    assert resp_no_tier.status_code == 200
    assert resp_no_tier.json()["tier"] is None
    assert sync_calls == []

    resp_with_tier = client.post("/login", json={"user_id": "user_alice_vip", "tier": "vip"})
    assert resp_with_tier.status_code == 200
    assert resp_with_tier.json()["tier"] == "vip"
    assert sync_calls == [("user_alice_vip", [{"trait_key": "tier", "trait_value": "vip"}])]


def test_payment_rejects_boolean_amount_with_422(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = False

    true_resp = client.post("/payment", json={"amount": True})
    assert true_resp.status_code == 422

    false_resp = client.post("/payment", json={"amount": False})
    assert false_resp.status_code == 422


def test_dark_mode_ui_controls_theme_class(client, set_flags):
    set_flags["dark_mode_ui"]["enabled"] = True
    assert "theme-dark" in client.get("/").text
    set_flags["dark_mode_ui"]["enabled"] = False
    assert "theme-dark" not in client.get("/").text


def test_b_needs_a_warning_shown_when_promo_on_and_new_checkout_off(client, set_flags):
    set_flags["promo_discount_engine"]["enabled"] = True
    set_flags["new_checkout_flow"]["enabled"] = False
    html = client.get("/products").text
    assert "B needs A Misconfiguration" in html


def test_vip_pricing_override_applies_30_percent_discount(client, set_flags):
    set_flags["vip_pricing_override"] = {"enabled": True, "feature_state_value": "vip_30_off", "is_server_key_only": False}
    html = client.get("/products").text
    assert "VIP 30% Off" in html
    assert "$41.30" in html  # 59.00 * 0.70


def test_payment_unprotected_ribbon_when_auth_disabled(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = False
    html = client.get("/payment").text
    assert "UNPROTECTED" in html
    set_flags["payment_auth_required"]["enabled"] = True
    html_safe = client.get("/payment").text
    assert 'id="payment-unprotected-ribbon" class="ribbon-danger hidden"' in html_safe


def test_fraud_scoring_strict_blocks_high_risk_amount(client, set_flags):
    set_flags["payment_auth_required"]["enabled"] = False
    set_flags["fraud_scoring_strict"]["feature_state_value"] = "0.60"
    resp = client.post("/payment", json={"amount": 1500.0})
    assert resp.status_code == 403
    assert "fraud_scoring_strict" in resp.json()["detail"]


def test_identity_switcher_and_inspector_snapshot(client, set_flags):
    sw = client.post("/switch-identity", data={"user_id": "user_alice_vip"}, follow_redirects=False)
    assert sw.status_code == 303
    assert sw.cookies.get("demo_user") == "user_alice_vip"

    insp = client.get("/api/flags/inspector")
    assert insp.status_code == 200
    body = insp.json()
    assert body["identity"]["identifier"] == "user_alice_vip"
    assert body["identity"]["traits"]["tier"] == "vip"
    assert any(f["name"] == "dark_mode_ui" and "code_snippet" in f for f in body["flags"])


def test_scenario_lab_renders_and_respects_demo_mode_guard(client, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    lab_resp = client.get("/lab")
    assert lab_resp.status_code == 200
    assert "Simulated rogue edit made directly in Flagsmith" in lab_resp.text
    assert "Scenario 1" in lab_resp.text
    assert "Scenario 8" in lab_resp.text

    monkeypatch.setenv("DEMO_MODE", "false")
    assert client.get("/lab").status_code == 403
    assert client.post("/api/lab/scenario/1").status_code == 403
    assert client.post("/api/lab/reset").status_code == 403
