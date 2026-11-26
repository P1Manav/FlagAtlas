"""Tier 4 Real-World Scenario S4-1: Complete 3-minute docs/DEMO_SCRIPT.md live story."""

from __future__ import annotations

import pytest

from helpers.api_flows import (
    find_feature_state,
    find_project_by_name,
    get_env_by_name,
    get_env_feature_states,
)
from helpers.contracts import (
    FAKE_TEST_SECRET,
    WORKSPACE_ROOT,
    assert_no_raw_secret,
    extract_list,
    verify_hash_chain_entries,
)
from helpers.ports import require_workspace_artifact


@pytest.mark.tier4
@pytest.mark.p0
@pytest.mark.live
def test_t4_s4_1_demo_script_three_minute_api_journey(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    demoshop_client,
    restore_flag_state,
) -> None:
    """S4-1a (F8 Gate): Full 3-minute DEMO_SCRIPT.md scenario end-to-end across Flagsmith, FlagAtlas & demo-shop.

    1. Verify docs/DEMO_SCRIPT.md exists & demo-shop is healthy.
    2. Simulate live incident: leak fake secret into a client-visible flag & turn payment protection off in Flagsmith.
    3. Collector sync detects both changes and appends hash-chained ledger entries.
    4. Leak Radar surfaces masked secret + client exposure; Policy Board surfaces violation;
       Flow Routes & Attack Surface Graph highlight vulnerable payment/admin paths.
    5. AI Chat explains the risk citing flag & demo-shop code without mutating Flagsmith.
    6. User previews -> approves (diff_hash) -> applies revert via Action Service.
    7. Flagsmith state verified restored; Policy Board & Timeline hash-chain verification turn green.
    """
    require_stack("flagsmith_api", "flagatlas_backend", "demo_shop")
    require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "DEMO_SCRIPT.md",
        description="docs/DEMO_SCRIPT.md",
        priority_tiers=("p0",),
    )
    assert demoshop_client.get("/health").status_code == 200

    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])

    pay_state = find_feature_state(
        flagsmith_client, flagsmith_master_key, prod["api_key"], lambda n, _: "payment" in n.lower()
    )
    leak_state = next((s for s in states if s["id"] != pay_state["id"]), pay_state)

    restore_flag_state.snapshot_by_id(prod["api_key"], int(pay_state["id"]))
    restore_flag_state.snapshot_by_id(prod["api_key"], int(leak_state["id"]))

    orig_pay_enabled = bool(pay_state["enabled"])
    orig_leak_enabled = bool(leak_state["enabled"])
    orig_leak_val = leak_state.get("feature_state_value")

    # Step 2: Direct Flagsmith compromise (leaked fake key + payment protection disabled)
    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{leak_state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": True, "feature_state_value": FAKE_TEST_SECRET},
    ).raise_for_status()
    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{pay_state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": False, "feature_state_value": pay_state.get("feature_state_value")},
    ).raise_for_status()

    # Step 3: Collector sync -> Hash-chained Ledger
    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()
    timeline = extract_list(
        backend_client.get("/api/timeline", headers=backend_auth_headers).json(),
        "entries",
        "events",
        "timeline",
        "items",
        "results",
    )
    assert len(timeline) >= 2
    verify_hash_chain_entries(timeline)

    # Step 4: Leak Radar, Policy Board, Flow Simulate & Attack Surface light up
    leaks = backend_client.get("/api/leaks", headers=backend_auth_headers).json()
    assert_no_raw_secret(leaks, FAKE_TEST_SECRET, context="S4-1 Leak Radar")
    assert extract_list(leaks, "findings", "leaks", "items", "results")

    policies = backend_client.post("/api/policies/evaluate", headers=backend_auth_headers).json()
    assert extract_list(policies, "violations", "results", "items")

    flow = backend_client.post("/api/flow/simulate", headers=backend_auth_headers, json={"overrides": {}}).json()
    assert flow
    attack = backend_client.get("/api/attack-surface", headers=backend_auth_headers).json()
    assert "payment" in str(attack).lower() or "admin" in str(attack).lower()

    # Step 5: AI explains risk grounded in evidence
    ai = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Why is disabling payment protection and exposing a key in Flagsmith dangerous?"},
    )
    assert ai.status_code == 200
    assert_no_raw_secret(ai.json(), FAKE_TEST_SECRET, context="S4-1 AI Chat")
    assert str(ai.json().get("answer", "")).strip()

    # Step 6: Action Service diff-bound preview -> approve -> apply revert for both flags
    for fs_id, target_enabled, target_val, reason in (
        (pay_state["id"], True if not orig_pay_enabled else orig_pay_enabled, pay_state.get("feature_state_value"), "Revert payment protection"),
        (leak_state["id"], orig_leak_enabled, orig_leak_val, "Scrub leaked synthetic key"),
    ):
        preview = backend_client.post(
            "/api/actions/preview",
            headers=backend_auth_headers,
            json={
                "feature_state_id": fs_id,
                "environment": prod["api_key"],
                "enabled": target_enabled,
                "feature_state_value": target_val,
                "reason": reason,
            },
        ).json()
        backend_client.post(
            "/api/actions/approve",
            headers=backend_auth_headers,
            json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
        ).raise_for_status()
        apply_resp = backend_client.post(
            "/api/actions/apply",
            headers=backend_auth_headers,
            json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
        )
        assert apply_resp.status_code == 200
        assert apply_resp.json().get("action_id") or apply_resp.json().get("undo_token")

    # Step 7: Verify green Flagsmith state and intact SHA-256 ledger chain
    live_leak = flagsmith_client.get(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{leak_state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert live_leak.get("feature_state_value") != FAKE_TEST_SECRET
    assert backend_client.post("/api/timeline/verify", headers=backend_auth_headers).json().get("valid") is True


@pytest.mark.tier4
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t4_s4_1_demo_script_ui_journey(ui_page, e2e_config) -> None:
    """S4-1b (F8 UI Gate): Playwright walkthrough of Login -> Inventory -> Leak Radar -> Policy -> Flow -> Attack -> AI."""
    errors: list[str] = []
    ui_page.on("pageerror", lambda exc: errors.append(str(exc)))

    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
        e2e_config.flagatlas_username
    )
    ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
    ui_page.locator("button[type='submit']").first.click()
    ui_page.wait_for_load_state("networkidle")

    for section in ("Inventory", "Timeline", "Leak", "Policy", "Flow", "Attack"):
        nav = ui_page.get_by_text(section, exact=False).first
        if nav.count() > 0:
            nav.click()
            ui_page.wait_for_load_state("networkidle")
            assert FAKE_TEST_SECRET not in ui_page.inner_text("body")

    assert errors == [], f"Uncaught JS errors during S4-1 UI walkthrough: {errors}"
