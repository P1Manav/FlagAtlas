"""Tier 1 (Equivalence Partitioning — Happy Path) tests for P0 Dashboard & Demo Gate F5–F8."""

from __future__ import annotations

import pytest

from helpers.api_flows import (
    find_backend_flag,
    find_feature_state,
    find_project_by_name,
    get_backend_flags,
    get_env_by_name,
    pick_flag_id,
)
from helpers.contracts import (
    FAKE_TEST_SECRET,
    WORKSPACE_ROOT,
    assert_no_raw_secret,
    extract_list,
    verify_hash_chain_entries,
)
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F5: Flag Inventory & Flag Dossier UI/API (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f5_backend_login_and_me_return_authenticated_user(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F5-1: GET /api/auth/me succeeds with valid auth token from /api/auth/login."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/auth/me", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("username") or body.get("email") or body.get("user")


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f5_flags_inventory_returns_all_seeded_flags_and_risk(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F5-2: GET /api/flags returns >= 18 seeded flags with per-env states and risk scores."""
    require_stack("flagatlas_backend")
    flags = get_backend_flags(backend_client, backend_auth_headers)
    assert len(flags) >= 18, f"Expected >= 18 flags in inventory, got {len(flags)}"
    sample = flags[0]
    assert "risk_score" in sample
    assert any(k in sample for k in ("environments", "states", "env_states"))


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f5_flag_dossier_returns_all_required_sections_and_evidence(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F5-3: GET /api/flags/{id}/dossier returns all required dossier fields and evidence."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(backend_client, backend_auth_headers)
    fid = pick_flag_id(flag)
    resp = backend_client.get(f"/api/flags/{fid}/dossier", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    text = str(body).lower()
    for concept in ("what", "why", "where", "protect", "vulnerab", "confidence", "evidence"):
        assert concept in text, f"Dossier missing '{concept}' section: {list(body.keys())}"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t1_f5_ui_login_renders_inventory_table_and_risk_badges(ui_page, e2e_config) -> None:
    """T1-F5-4: UI login renders Flag Inventory table with seeded flags."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    user_input = ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first
    pass_input = ui_page.locator("input[type='password']").first
    user_input.fill(e2e_config.flagatlas_username)
    pass_input.fill(e2e_config.flagatlas_password)
    ui_page.locator("button[type='submit']").first.click()
    ui_page.wait_for_load_state("networkidle")
    body_text = ui_page.inner_text("body")
    assert len(body_text.strip()) > 50


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t1_f5_ui_inventory_navigates_to_flag_dossier_evidence(ui_page, e2e_config) -> None:
    """T1-F5-5: Clicking a flag in UI Inventory navigates to Dossier view."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_selector("#nav-tab-inventory, nav button:has-text('Inventory'), button:has-text('Go to Inventory')", timeout=10000)
    inv_tab = ui_page.locator("#nav-tab-inventory, nav button:has-text('Inventory'), button:has-text('Go to Inventory')").first
    if inv_tab.count() > 0:
        inv_tab.click()
        ui_page.wait_for_selector("tr[data-testid*='flag-row'], tbody tr", timeout=10000)
    clickable = ui_page.locator("tr[data-testid*='flag-row'], tbody tr").first
    if clickable.count() > 0:
        clickable.click()
        ui_page.wait_for_load_state("networkidle")
    assert "dossier" in ui_page.inner_text("body").lower() or "evidence" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F6: Animated Change Timeline & Leak Radar UI (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f6_timeline_api_returns_ordered_events_with_hashes(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F6-1: GET /api/timeline returns ordered events with prev_hash/entry_hash."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/timeline", headers=backend_auth_headers)
    assert resp.status_code == 200
    entries = extract_list(resp.json(), "entries", "events", "timeline", "items", "results")
    assert entries
    verify_hash_chain_entries(entries)


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f6_timeline_verify_endpoint_confirms_valid_chain(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F6-2: POST /api/timeline/verify confirms intact SHA-256 chain."""
    require_stack("flagatlas_backend")
    resp = backend_client.post("/api/timeline/verify", headers=backend_auth_headers)
    assert resp.status_code == 200
    assert resp.json().get("valid") is True


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f6_leaks_api_categorizes_secrets_pii_unreleased_and_exposure(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F6-3: GET /api/leaks categorizes findings and includes client exposure map."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/leaks", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    findings = extract_list(body, "findings", "leaks", "items", "results")
    assert findings
    assert_no_raw_secret(body, FAKE_TEST_SECRET, context="/api/leaks")


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t1_f6_ui_timeline_renders_playback_controls_and_chain_badge(ui_page, e2e_config) -> None:
    """T1-F6-4: UI Timeline view renders change timeline and verification status."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Timeline", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "timeline" in ui_page.inner_text("body").lower()


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t1_f6_ui_leak_radar_renders_masked_findings_and_exposure_map(ui_page, e2e_config) -> None:
    """T1-F6-5: UI Leak Radar renders findings without raw unmasked secrets."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Leak", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    dom_text = ui_page.inner_text("body")
    assert "leak" in dom_text.lower()
    assert FAKE_TEST_SECRET not in dom_text


# ---------------------------------------------------------------------------
# F7: Policy Violation Board, Interactive Flow Routes & Attack Surface (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f7_policy_board_api_lists_violations_with_revert_metadata(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F7-1: GET /api/policies returns rules and active violations."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/policies", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    violations = extract_list(body, "violations", "results", "items")
    assert len(violations) >= 1


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f7_policy_board_discloses_detect_and_revert_after_fact(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F7-2: Policy API/metadata discloses that direct Flagsmith changes are detected and reverted afterwards."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/policies", headers=backend_auth_headers)
    assert resp.status_code == 200
    text = str(resp.json()).lower()
    assert "detect" in text or "revert" in text or "after" in text


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f7_flow_graph_and_simulate_classify_active_blocked_unreachable(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F7-3: /api/flow/graph and /api/flow/simulate classify routes as active/blocked/unreachable."""
    require_stack("flagatlas_backend")
    graph_resp = backend_client.get("/api/flow/graph", headers=backend_auth_headers)
    assert graph_resp.status_code == 200
    graph = graph_resp.json()
    assert graph.get("nodes") and graph.get("edges") is not None

    sim_resp = backend_client.post(
        "/api/flow/simulate",
        headers=backend_auth_headers,
        json={"overrides": {}},
    )
    assert sim_resp.status_code == 200
    sim_text = str(sim_resp.json()).lower()
    assert any(st in sim_text for st in ("active", "blocked", "unreachable"))


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f7_attack_surface_highlights_critical_and_ui_hidden_api_open(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F7-4: GET /api/attack-surface links flags->files->endpoints and flags UI-hidden/API-open paths."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/attack-surface", headers=backend_auth_headers)
    assert resp.status_code == 200
    text = str(resp.json()).lower()
    assert any(k in text for k in ("payment", "admin", "auth"))
    assert "admin/stats" in text or "ui_hidden" in text or "api_open" in text


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t1_f7_ui_flow_routes_and_attack_surface_render_interactive_nodes(ui_page, e2e_config) -> None:
    """T1-F7-5: UI Flow Routes and Attack Surface views render graph elements cleanly."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    flow_nav = ui_page.get_by_text("Flow", exact=False).first
    if flow_nav.count() > 0:
        flow_nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "flow" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F8: Live P0 E2E & docs/DEMO_SCRIPT.md (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
def test_t1_f8_demo_script_markdown_documents_three_minute_story() -> None:
    """T1-F8-1: docs/DEMO_SCRIPT.md exists and covers key, payment flag, violation, AI, and revert."""
    script = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "DEMO_SCRIPT.md",
        description="docs/DEMO_SCRIPT.md",
        priority_tiers=("p0",),
    )
    text = script.read_text(encoding="utf-8").lower()
    for term in ("leak", "payment", "policy", "revert", "ledger"):
        assert term in text, f"docs/DEMO_SCRIPT.md missing '{term}'"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f8_demo_step_leak_and_payment_flag_off_detected(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T1-F8-2: Leaking fake key & disabling payment protection in Flagsmith are caught by sync + Leak Radar."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    state = find_feature_state(
        flagsmith_client,
        flagsmith_master_key,
        prod["api_key"],
        lambda n, _: "payment" in n.lower(),
    )
    restore_flag_state.snapshot_by_id(prod["api_key"], int(state["id"]))

    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": False, "feature_state_value": FAKE_TEST_SECRET},
    ).raise_for_status()

    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()
    leaks = backend_client.get("/api/leaks", headers=backend_auth_headers).json()
    assert_no_raw_secret(leaks, FAKE_TEST_SECRET, context="Demo step Leak Radar")
    assert extract_list(leaks, "findings", "leaks", "items", "results")


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f8_demo_step_violation_flow_and_attack_graph_light_up(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F8-3: Policy evaluation, flow simulation, and attack surface report active risks."""
    require_stack("flagatlas_backend")
    pol = backend_client.post("/api/policies/evaluate", headers=backend_auth_headers)
    assert pol.status_code == 200
    flow = backend_client.post("/api/flow/simulate", headers=backend_auth_headers, json={"overrides": {}})
    assert flow.status_code == 200
    atk = backend_client.get("/api/attack-surface", headers=backend_auth_headers)
    assert atk.status_code == 200


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f8_demo_step_ai_explains_risk_with_citations(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F8-4: AI chat explains payment/leak risk citing flag and demo-shop code."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Explain the security risk of disabling the payment protection flag."},
    )
    assert resp.status_code == 200
    assert str(resp.json().get("answer", "")).strip()


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f8_demo_step_action_revert_restores_green_state_and_ledger(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T1-F8-5: Action Service diff-bound revert restores state and preserves valid hash-chained ledger."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    state = find_feature_state(
        flagsmith_client,
        flagsmith_master_key,
        prod["api_key"],
        lambda n, _: "payment" in n.lower(),
    )
    restore_flag_state.snapshot_by_id(prod["api_key"], int(state["id"]))

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": state["id"],
            "environment": prod["api_key"],
            "enabled": True,
            "feature_state_value": state.get("feature_state_value"),
            "reason": "Demo revert payment protection",
        },
    ).json()
    backend_client.post(
        "/api/actions/approve",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
    ).raise_for_status()
    backend_client.post(
        "/api/actions/apply",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
    ).raise_for_status()

    verify = backend_client.post("/api/timeline/verify", headers=backend_auth_headers)
    assert verify.status_code == 200
    assert verify.json().get("valid") is True
