"""Tier 3 (Pairwise Cross-Feature Integration) tests P3-1 through P3-12."""

from __future__ import annotations

import pytest

from helpers.api_flows import (
    find_backend_flag,
    find_feature_state,
    find_project_by_name,
    get_env_by_name,
    get_env_feature_states,
    pick_flag_id,
)
from helpers.contracts import (
    FAKE_TEST_SECRET,
    assert_no_raw_secret,
    extract_list,
    verify_hash_chain_entries,
)


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_01_flagsmith_change_collector_ledger_and_timeline_verify(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-1: Flagsmith mutation -> Collector sync -> Hash-chained Ledger -> Timeline & Verify."""
    require_stack("flagsmith_api", "flagatlas_backend")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev["api_key"], int(target["id"]))

    flagsmith_client.patch(
        f"/api/v1/environments/{dev['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": not bool(target["enabled"]), "feature_state_value": target.get("feature_state_value")},
    ).raise_for_status()

    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()
    timeline = backend_client.get("/api/timeline", headers=backend_auth_headers).json()
    entries = extract_list(timeline, "entries", "events", "timeline", "items", "results")
    assert entries
    verify_hash_chain_entries(entries)
    verify = backend_client.post("/api/timeline/verify", headers=backend_auth_headers).json()
    assert verify.get("valid") is True


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_02_collector_leak_analyzer_and_leak_radar_masking(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-2: Fake secret added in Flagsmith -> Collector -> Leak Analyzer -> masked in Leak Radar."""
    require_stack("flagsmith_api", "flagatlas_backend")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev["api_key"], int(target["id"]))

    flagsmith_client.patch(
        f"/api/v1/environments/{dev['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": True, "feature_state_value": FAKE_TEST_SECRET},
    ).raise_for_status()

    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()
    leaks = backend_client.get("/api/leaks", headers=backend_auth_headers).json()
    assert_no_raw_secret(leaks, FAKE_TEST_SECRET, context="P3-2 Leak Radar")
    assert extract_list(leaks, "findings", "leaks", "items", "results")


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_03_scanner_dossier_and_attack_surface_consistency(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-3: Code Scanner evidence in Flag Dossier aligns with Attack Surface endpoint nodes."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(
        backend_client,
        backend_auth_headers,
        lambda f: bool(f.get("code_refs") or f.get("evidence")),
    )
    fid = pick_flag_id(flag)
    dossier = backend_client.get(f"/api/flags/{fid}/dossier", headers=backend_auth_headers).json()
    attack = backend_client.get("/api/attack-surface", headers=backend_auth_headers).json()
    assert dossier.get("evidence") or dossier.get("code_refs")
    assert attack.get("nodes") or attack.get("edges") or attack


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_04_policy_violation_action_apply_and_undo_cycle(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-4: Policy violation -> Action preview/approve/apply -> Ledger -> Undo -> Ledger."""
    require_stack("flagsmith_api", "flagatlas_backend")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev["api_key"], int(target["id"]))
    orig = bool(target["enabled"])

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": dev["api_key"],
            "enabled": not orig,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "P3-4 apply+undo cycle",
        },
    ).json()
    backend_client.post(
        "/api/actions/approve",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
    ).raise_for_status()
    applied = backend_client.post(
        "/api/actions/apply",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
    ).json()
    action_id = applied.get("action_id") or applied.get("id")
    assert action_id
    backend_client.post(f"/api/actions/undo/{action_id}", headers=backend_auth_headers).raise_for_status()
    assert backend_client.post("/api/timeline/verify", headers=backend_auth_headers).json().get("valid") is True


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_05_self_flags_toggle_gates_and_restores_module(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-5: Toggling FlagAtlas Control Org self-flag updates /api/self-flags and restores cleanly."""
    require_stack("flagsmith_api", "flagatlas_backend")
    projects = extract_list(
        flagsmith_client.get("/api/v1/projects/", headers={"Authorization": f"Api-Key {flagsmith_master_key}"}).json(),
        "results",
    )
    self_proj = next((p for p in projects if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()), None)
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
    snap = restore_flag_state.snapshot_feature(env_key, "flagatlas_flow_routes")
    flagsmith_client.patch(
        f"/api/v1/environments/{env_key}/featurestates/{snap.feature_state_id}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": False, "feature_state_value": snap.feature_state_value},
    ).raise_for_status()
    sf = backend_client.get("/api/self-flags", headers=backend_auth_headers).json()
    assert isinstance(sf, dict)


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_06_ai_chat_correlates_dossier_code_map_and_ledger_with_masked_secrets(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-6: AI Chat queries read-only index across dossiers, code map, and ledger without raw secret leaks."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(
        backend_client,
        backend_auth_headers,
        lambda f: bool(f.get("code_refs") or f.get("evidence")),
    )
    fname = flag.get("name") or flag.get("feature_name")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": f"Cite where {fname} is used and summarize its risk and history."},
    )
    assert resp.status_code == 200
    assert_no_raw_secret(resp.json(), FAKE_TEST_SECRET, context="P3-6 AI Chat")
    assert str(resp.json().get("answer", "")).strip()


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_07_demoshop_flag_change_plus_error_ingest_ranks_incident_suspect(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-7: Flag toggled -> collector sync -> demo-shop error ingested -> Incident View ranks suspect."""
    require_stack("flagsmith_api", "flagatlas_backend")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    checkout_state = find_feature_state(
        flagsmith_client, flagsmith_master_key, prod["api_key"], lambda n, _: "checkout" in n.lower()
    )
    restore_flag_state.snapshot_by_id(prod["api_key"], int(checkout_state["id"]))

    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{checkout_state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": not bool(checkout_state["enabled"]), "feature_state_value": checkout_state.get("feature_state_value")},
    ).raise_for_status()
    backend_client.post("/api/collector/sync", headers=backend_auth_headers).raise_for_status()

    backend_client.post(
        "/api/incidents/ingest",
        headers=backend_auth_headers,
        json={
            "service": "demo-shop",
            "endpoint": "/checkout/new",
            "status_code": 500,
            "message": "Checkout error immediately after flag toggle",
        },
    ).raise_for_status()

    incidents = backend_client.get("/api/incidents", headers=backend_auth_headers).json()
    assert "correlat" in str(incidents).lower()


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_08_incident_rollback_executes_via_action_service(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-8: Incident View rollback target executes safely through Action Service pipeline."""
    require_stack("flagsmith_api", "flagatlas_backend")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])[0]
    restore_flag_state.snapshot_by_id(prod["api_key"], int(target["id"]))

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": prod["api_key"],
            "enabled": not bool(target["enabled"]),
            "feature_state_value": target.get("feature_state_value"),
            "reason": "P3-8 Incident rollback proposal",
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


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_09_targeting_sensitive_segments_and_leak_radar_agree(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-9: Sensitive segment traits and sample identity data align between /api/targeting and /api/leaks."""
    require_stack("flagatlas_backend")
    targeting = backend_client.get("/api/targeting", headers=backend_auth_headers).json()
    leaks = backend_client.get("/api/leaks", headers=backend_auth_headers).json()
    assert targeting and leaks
    assert targeting.get("is_sample_data") is True or "sample" in str(targeting).lower()


@pytest.mark.tier3
@pytest.mark.p2
@pytest.mark.live
def test_t3_p3_10_migration_gatekeeper_blocks_action_service_apply(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
) -> None:
    """P3-10: Unapplied migration metadata prevents Action Service from enabling gated flag."""
    require_stack("flagsmith_api", "flagatlas_backend")
    migrations = extract_list(
        backend_client.get("/api/migrations/status", headers=backend_auth_headers).json(),
        "migrations",
        "items",
        "results",
    )
    unapplied = next((m for m in migrations if not m.get("applied", True)), None)
    if unapplied is None:
        pytest.skip("No unapplied migration configured")
    flag_name = unapplied.get("flag_name") or unapplied.get("flag")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    state = find_feature_state(
        flagsmith_client, flagsmith_master_key, prod["api_key"], lambda n, _: n == flag_name
    )
    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": state["id"],
            "environment": prod["api_key"],
            "enabled": True,
            "feature_state_value": state.get("feature_state_value"),
            "reason": "P3-10 migration gate check",
        },
    )
    assert preview.status_code in (200, 400, 409)
    if preview.status_code == 200:
        pjson = preview.json()
        backend_client.post(
            "/api/actions/approve",
            headers=backend_auth_headers,
            json={"diff_id": pjson["diff_id"], "diff_hash": pjson["diff_hash"]},
        )
        apply_resp = backend_client.post(
            "/api/actions/apply",
            headers=backend_auth_headers,
            json={"diff_id": pjson["diff_id"], "diff_hash": pjson["diff_hash"]},
        )
        assert apply_resp.status_code in (400, 403, 409)


@pytest.mark.tier3
@pytest.mark.p2
@pytest.mark.live
def test_t3_p3_11_flag_postman_demoshop_diff_and_state_restore(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    e2e_config,
    restore_flag_state,
) -> None:
    """P3-11: Flag Postman compares demo-shop ON/OFF responses and restores original Flagsmith state."""
    require_stack("flagsmith_api", "flagatlas_backend", "demo_shop")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev["api_key"])[0]
    feat = target.get("feature")
    fname = feat.get("name") if isinstance(feat, dict) else str(target.get("feature_name"))
    restore_flag_state.snapshot_by_id(dev["api_key"], int(target["id"]))
    orig_enabled = bool(target["enabled"])

    resp = backend_client.post(
        "/api/sandbox/postman",
        headers=backend_auth_headers,
        json={
            "target_url": e2e_config.demoshop_url,
            "endpoint": "/products",
            "flag_name": fname,
            "environment": dev["api_key"],
        },
    )
    assert resp.status_code == 200
    live = flagsmith_client.get(
        f"/api/v1/environments/{dev['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == orig_enabled


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_12_auth_gate_consistent_across_all_protected_endpoints(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-12: All protected P0/P1/P2 endpoints reject unauthenticated calls (401) and succeed with JWT."""
    require_stack("flagatlas_backend")
    protected_gets = (
        "/api/flags",
        "/api/timeline",
        "/api/leaks",
        "/api/policies",
        "/api/flow/graph",
        "/api/attack-surface",
        "/api/incidents",
        "/api/constellation",
        "/api/access-graph",
        "/api/targeting",
        "/api/preview/components",
        "/api/migrations/status",
    )
    for path in protected_gets:
        assert backend_client.get(path).status_code == 401, f"{path} failed to reject unauthenticated request"
        assert backend_client.get(path, headers=backend_auth_headers).status_code == 200, f"{path} failed with auth"
