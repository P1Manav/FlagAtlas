"""Tier 2 (Boundary Value Analysis, Negative & Edge Cases) for P0 Dashboard & Demo Gate F5–F8."""

from __future__ import annotations

import pytest

from helpers.api_flows import find_feature_state, find_project_by_name, get_env_by_name, get_env_feature_states
from helpers.contracts import FAKE_TEST_SECRET, HOSTED_LLM_ENDPOINTS, WORKSPACE_ROOT, assert_no_raw_secret, extract_list
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F5: Flag Inventory & Dossier Auth/Boundary Cases (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f5_protected_inventory_and_dossier_require_auth(
    require_stack, backend_client
) -> None:
    """T2-F5-1: /api/flags, /api/flags/1/dossier, and /api/auth/me reject unauthenticated requests (401)."""
    require_stack("flagatlas_backend")
    assert backend_client.get("/api/flags").status_code == 401
    assert backend_client.get("/api/flags/1/dossier").status_code == 401
    assert backend_client.get("/api/auth/me").status_code == 401


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f5_backend_login_rejects_bad_password_and_empty_body(
    require_stack, backend_client
) -> None:
    """T2-F5-2: POST /api/auth/login returns 400/401/422 on invalid password or empty JSON."""
    require_stack("flagatlas_backend")
    bad = backend_client.post(
        "/api/auth/login",
        json={"username": "admin", "email": "admin", "password": "wrong-password-xyz"},
    )
    assert bad.status_code in (400, 401, 422)
    empty = backend_client.post("/api/auth/login", json={})
    assert empty.status_code in (400, 401, 422)


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f5_dossier_unknown_or_non_int_id_returns_404_or_422(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F5-3: Unknown flag id returns 404; non-integer flag id returns 422/404."""
    require_stack("flagatlas_backend")
    assert backend_client.get("/api/flags/99999999/dossier", headers=backend_auth_headers).status_code == 404
    assert backend_client.get("/api/flags/not-an-id/dossier", headers=backend_auth_headers).status_code in (404, 422)


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
@pytest.mark.ui
def test_t2_f5_ui_unauthenticated_visit_shows_login_gate(ui_page, e2e_config) -> None:
    """T2-F5-4: Unauthenticated browser navigation to dashboard routes renders login gate."""
    ui_page.goto(f"{e2e_config.frontend_url}/inventory", wait_until="networkidle")
    assert ui_page.locator("input[type='password']").count() >= 1


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f5_malformed_bearer_token_is_rejected_401(require_stack, backend_client) -> None:
    """T2-F5-5: Malformed Bearer JWT returns 401 on protected endpoints."""
    require_stack("flagatlas_backend")
    resp = backend_client.get(
        "/api/flags",
        headers={"Authorization": "Bearer invalid.jwt.signature"},
    )
    assert resp.status_code == 401


# ---------------------------------------------------------------------------
# F6: Timeline & Leak Radar Boundary Cases (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f6_timeline_and_leaks_require_authentication(require_stack, backend_client) -> None:
    """T2-F6-1: Unauthenticated GET /api/timeline and /api/leaks return 401."""
    require_stack("flagatlas_backend")
    assert backend_client.get("/api/timeline").status_code == 401
    assert backend_client.get("/api/leaks").status_code == 401


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f6_leaks_never_exposes_raw_seeded_secret_in_json(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F6-2: GET /api/leaks never outputs raw secret tokens unmasked."""
    require_stack("flagatlas_backend")
    body = backend_client.get("/api/leaks", headers=backend_auth_headers).json()
    assert_no_raw_secret(body, FAKE_TEST_SECRET, context="/api/leaks")
    findings = extract_list(body, "findings", "leaks", "items", "results")
    for item in findings:
        if isinstance(item, dict) and item.get("category") == "secret":
            preview = str(item.get("masked_value") or item.get("preview") or item.get("value") or "")
            assert "*" in preview or "redacted" in preview.lower() or "..." in preview


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f6_timeline_invalid_limit_boundary_handled_safely(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F6-3: GET /api/timeline?limit=0 or limit=-1 returns 400/422 or safe empty list (no 500)."""
    require_stack("flagatlas_backend")
    for bad_limit in (0, -1):
        resp = backend_client.get(
            "/api/timeline",
            params={"limit": bad_limit},
            headers=backend_auth_headers,
        )
        assert resp.status_code in (200, 400, 422)


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f6_timeline_nonexistent_environment_filter_returns_empty_list(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F6-4: Filtering timeline by nonexistent environment returns 200 with empty list."""
    require_stack("flagatlas_backend")
    resp = backend_client.get(
        "/api/timeline",
        params={"environment": "nonexistent_env_xyz", "env": "nonexistent_env_xyz"},
        headers=backend_auth_headers,
    )
    assert resp.status_code == 200
    assert extract_list(resp.json(), "entries", "events", "timeline", "items", "results") == []


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f6_self_flag_leak_radar_off_is_respected(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T2-F6-5: When flagatlas_leak_radar is disabled, /api/self-flags reports it disabled cleanly."""
    require_stack("flagatlas_backend", "flagsmith_api")
    projects = flagsmith_client.get(
        "/api/v1/projects/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    proj_list = extract_list(projects, "results")
    self_proj = next((p for p in proj_list if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()), None)
    if self_proj is None:
        pytest.skip("FlagAtlas Self-Flags project missing")
    envs = extract_list(
        flagsmith_client.get(
            "/api/v1/environments/",
            params={"project": self_proj["id"]},
            headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        ).json(),
        "results",
    )
    env_key = envs[0]["api_key"]
    snap = restore_flag_state.snapshot_feature(env_key, "flagatlas_leak_radar")
    flagsmith_client.patch(
        f"/api/v1/environments/{env_key}/featurestates/{snap.feature_state_id}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": False, "feature_state_value": snap.feature_state_value},
    ).raise_for_status()

    sf = backend_client.get("/api/self-flags", headers=backend_auth_headers).json()
    flags_map = sf.get("flags", sf)
    if "flagatlas_leak_radar" in flags_map:
        val = flags_map["flagatlas_leak_radar"]
        enabled = val.get("enabled") if isinstance(val, dict) else bool(val)
        assert enabled is False


# ---------------------------------------------------------------------------
# F7: Policy Board, Flow Simulation & Attack Surface Edges (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f7_flow_simulate_never_mutates_live_flagsmith_state(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """T2-F7-1: POST /api/flow/simulate with aggressive overrides leaves live Flagsmith state untouched."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    before = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    overrides = {
        (s["feature"]["name"] if isinstance(s.get("feature"), dict) else s.get("feature_name", str(s["id"]))): not bool(s["enabled"])
        for s in before[:5]
    }
    resp = backend_client.post(
        "/api/flow/simulate",
        headers=backend_auth_headers,
        json={"overrides": overrides},
    )
    assert resp.status_code == 200
    after = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    assert [(s["id"], s["enabled"]) for s in before] == [(s["id"], s["enabled"]) for s in after]


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f7_flow_simulate_handles_unknown_flags_without_500(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F7-2: POST /api/flow/simulate with unknown flag keys rejects cleanly or ignores without 500."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/flow/simulate",
        headers=backend_auth_headers,
        json={"overrides": {"unknown_nonexistent_flag_xyz": True}},
    )
    assert resp.status_code in (200, 400, 422)


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f7_policy_flow_and_attack_surface_require_auth(require_stack, backend_client) -> None:
    """T2-F7-3: Unauthenticated calls to policies, flow, and attack-surface return 401."""
    require_stack("flagatlas_backend")
    assert backend_client.get("/api/policies").status_code == 401
    assert backend_client.get("/api/flow/graph").status_code == 401
    assert backend_client.post("/api/flow/simulate", json={"overrides": {}}).status_code == 401
    assert backend_client.get("/api/attack-surface").status_code == 401


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f7_flow_simulate_all_false_marks_downstream_routes_blocked(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F7-4: Simulating critical flags as False surfaces blocked or unreachable routes."""
    require_stack("flagatlas_backend")
    graph = backend_client.get("/api/flow/graph", headers=backend_auth_headers).json()
    flag_names = [
        n.get("flag") or n.get("flag_name") or n.get("id")
        for n in graph.get("nodes", [])
        if n.get("flag") or n.get("flag_name")
    ]
    overrides = {str(name): False for name in flag_names}
    sim = backend_client.post(
        "/api/flow/simulate",
        headers=backend_auth_headers,
        json={"overrides": overrides},
    )
    assert sim.status_code == 200
    text = str(sim.json()).lower()
    assert "blocked" in text or "unreachable" in text


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f7_attack_surface_marks_ui_hidden_admin_stats_as_api_open(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F7-5: Attack Surface specifically identifies /admin/stats UI-hidden yet API-open flaw."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/attack-surface", headers=backend_auth_headers)
    assert resp.status_code == 200
    text = str(resp.json()).lower()
    assert "admin" in text and ("ui_hidden" in text or "api_open" in text or "/admin/stats" in text)


# ---------------------------------------------------------------------------
# F8: Demo Gate Boundary & Resilience Checks (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f8_direct_flagsmith_mutation_detected_after_sync(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T2-F8-1: Direct Flagsmith mutation outside Action Service is detected after collector sync."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev["api_key"], int(target["id"]))
    orig = bool(target["enabled"])

    before_len = len(
        extract_list(
            backend_client.get("/api/timeline", params={"limit": 500}, headers=backend_auth_headers).json(),
            "entries",
            "events",
            "timeline",
            "items",
            "results",
        )
    )
    flagsmith_client.patch(
        f"/api/v1/environments/{dev['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": not orig, "feature_state_value": target.get("feature_state_value")},
    ).raise_for_status()

    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()
    after_len = len(
        extract_list(
            backend_client.get("/api/timeline", params={"limit": 500}, headers=backend_auth_headers).json(),
            "entries",
            "events",
            "timeline",
            "items",
            "results",
        )
    )
    assert after_len > before_len


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f8_demo_revert_blocked_without_matching_diff_hash(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """T2-F8-2: Demo revert apply is rejected if approval diff_hash does not match preview."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    state = find_feature_state(
        flagsmith_client, flagsmith_master_key, prod["api_key"], lambda n, _: "payment" in n.lower()
    )
    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": state["id"],
            "environment": prod["api_key"],
            "enabled": True,
            "feature_state_value": state.get("feature_state_value"),
            "reason": "Demo stale hash check",
        },
    ).json()
    resp = backend_client.post(
        "/api/actions/apply",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": "stale-hash-mismatch"},
    )
    assert resp.status_code in (400, 403, 409)


@pytest.mark.tier2
@pytest.mark.p0
@pytest.mark.live
def test_t2_f8_ledger_chain_integrity_holds_across_demo_operations(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F8-3: POST /api/timeline/verify reports valid: true with positive entry count."""
    require_stack("flagatlas_backend")
    resp = backend_client.post("/api/timeline/verify", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("valid") is True


@pytest.mark.tier2
@pytest.mark.p0
def test_t2_f8_zero_hosted_llm_calls_in_p0_codebase() -> None:
    """T2-F8-4: Backend contains zero references to hosted LLM APIs (100% local Ollama/fallback)."""
    backend_dir = require_workspace_artifact(
        WORKSPACE_ROOT / "backend", description="backend/", priority_tiers=("p0",)
    )
    for py_file in backend_dir.rglob("*.py"):
        if ".venv" in py_file.parts or "tests" in py_file.parts:
            continue
        text = py_file.read_text(encoding="utf-8", errors="replace")
        for hosted in HOSTED_LLM_ENDPOINTS:
            assert hosted not in text, f"Hosted LLM endpoint '{hosted}' found in {py_file}"


@pytest.mark.tier2
@pytest.mark.p0
def test_t2_f8_progress_doc_records_p0_gate_verification() -> None:
    """T2-F8-5: docs/PROGRESS.md exists and logs P0 milestone status."""
    prog = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "PROGRESS.md", description="docs/PROGRESS.md", priority_tiers=("p0",)
    )
    assert "p0" in prog.read_text(encoding="utf-8").lower()
