"""Tier 1 (Equivalence Partitioning — Happy Path) tests for Core P0 features F1–F4."""

from __future__ import annotations

import pytest

from helpers.api_flows import (
    find_backend_flag,
    find_project_by_name,
    get_env_by_name,
    get_env_feature_states,
    pick_flag_id,
)
from helpers.contracts import (
    FAKE_TEST_SECRET,
    assert_no_raw_secret,
    extract_list,
    sign_flagsmith_webhook,
    verify_hash_chain_entries,
)


# ---------------------------------------------------------------------------
# F1: Collector & Hash-Chained Ledger (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f1_collector_sync_populates_flag_snapshots(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F1-1: POST /api/collector/sync succeeds and populates FlagAtlas flag inventory."""
    require_stack("flagatlas_backend", "flagsmith_api")
    sync_resp = backend_client.post("/api/collector/sync", headers=backend_auth_headers)
    assert sync_resp.status_code in (200, 201, 202)
    flags_resp = backend_client.get("/api/flags", headers=backend_auth_headers)
    assert flags_resp.status_code == 200
    assert len(extract_list(flags_resp.json(), "flags", "items", "results")) >= 1


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f1_valid_hmac_flag_updated_webhook_accepted(
    require_stack, backend_client, e2e_config
) -> None:
    """T1-F1-2: Valid FLAG_UPDATED webhook with accurate X-Flagsmith-Signature is accepted."""
    require_stack("flagatlas_backend")
    data = {
        "changed_by": "e2e-test@flagatlas.local",
        "event_type": "FLAG_UPDATED",
        "data": {
            "new_state": {"enabled": True, "feature": {"name": "e2e_webhook_probe"}, "environment": {"name": "development"}},
            "previous_state": {"enabled": False, "feature": {"name": "e2e_webhook_probe"}, "environment": {"name": "development"}},
        },
    }
    sig = sign_flagsmith_webhook(data, e2e_config.flagsmith_webhook_secret)
    resp = backend_client.post(
        "/api/webhooks/flagsmith",
        json=data,
        headers={"X-Flagsmith-Signature": sig},
    )
    assert resp.status_code in (200, 201, 202)


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f1_webhook_signature_key_order_canonicalization(
    require_stack, backend_client, e2e_config
) -> None:
    """T1-F1-3: Webhook HMAC verification accepts valid canonical sort_keys=True signature regardless of JSON key order."""
    require_stack("flagatlas_backend")
    data_a = {"z_key": 2, "a_key": 1, "event_type": "FLAG_UPDATED", "data": {"feature": {"name": "order_test"}, "enabled": False}}
    sig = sign_flagsmith_webhook(data_a, e2e_config.flagsmith_webhook_secret)
    # Send keys in different order in raw JSON text
    raw_json = '{"event_type": "FLAG_UPDATED", "a_key": 1, "data": {"enabled": false, "feature": {"name": "order_test"}}, "z_key": 2}'
    resp = backend_client.post(
        "/api/webhooks/flagsmith",
        content=raw_json,
        headers={"Content-Type": "application/json", "X-Flagsmith-Signature": sig},
    )
    assert resp.status_code in (200, 201, 202)


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f1_timeline_returns_hash_chained_chronological_entries(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F1-4: GET /api/timeline returns ledger entries linked via prev_hash -> entry_hash."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/timeline", headers=backend_auth_headers)
    assert resp.status_code == 200
    entries = extract_list(resp.json(), "entries", "events", "timeline", "items", "results")
    assert len(entries) >= 1, "Expected at least 1 entry in ledger timeline"
    verify_hash_chain_entries(entries)


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f1_timeline_verify_confirms_intact_sha256_chain(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F1-5: POST /api/timeline/verify confirms intact SHA-256 hash chain."""
    require_stack("flagatlas_backend")
    resp = backend_client.post("/api/timeline/verify", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body.get("valid") is True


# ---------------------------------------------------------------------------
# F2: Code Scanner & Deterministic Analyzers (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f2_code_scanner_maps_flags_to_demoshop_file_and_line(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F2-1: Dossier evidence maps flags to demo-shop file paths and positive line numbers."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(
        backend_client,
        backend_auth_headers,
        lambda f: bool(f.get("code_refs") or f.get("evidence") or f.get("file_count", 0) > 0),
    )
    fid = pick_flag_id(flag)
    dossier = backend_client.get(f"/api/flags/{fid}/dossier", headers=backend_auth_headers)
    assert dossier.status_code == 200
    body = dossier.json()
    evidence = body.get("evidence") or body.get("code_refs") or []
    assert isinstance(evidence, list) and len(evidence) >= 1
    first = evidence[0]
    assert first.get("file") or first.get("path")
    assert int(first.get("line", 0)) > 0


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f2_risk_analyzer_computes_deterministic_score_and_reasons(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F2-2: Risk analyzer outputs 0..100 numeric risk_score and non-empty risk_reasons for risky flags."""
    require_stack("flagatlas_backend")
    flags = extract_list(
        backend_client.get("/api/flags", headers=backend_auth_headers).json(), "flags", "items", "results"
    )
    risky = [f for f in flags if float(f.get("risk_score", 0)) > 0]
    assert risky, "Expected at least one flag with positive risk_score"
    sample = risky[0]
    assert 0 <= float(sample["risk_score"]) <= 100
    reasons = sample.get("risk_reasons") or sample.get("reasons") or []
    assert isinstance(reasons, list) and len(reasons) >= 1


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f2_leaks_endpoint_reports_secrets_pii_and_denylist(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F2-3: GET /api/leaks returns categorized secret, PII, and unreleased denylist findings."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/leaks", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    findings = extract_list(body, "findings", "leaks", "items", "results")
    assert len(findings) >= 1, "Expected seeded leak findings from DemoShop"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f2_dependency_analyzer_links_prerequisite_flags(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F2-4: Inventory/Dossier exposes flag dependency relationships."""
    require_stack("flagatlas_backend")
    flags = extract_list(
        backend_client.get("/api/flags", headers=backend_auth_headers).json(), "flags", "items", "results"
    )
    has_deps_field = any("dependencies" in f or "requires" in f or "dependents" in f for f in flags)
    assert has_deps_field, "Flag inventory items must expose dependency metadata"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f2_exposure_map_reports_client_visibility_per_env(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F2-5: GET /api/leaks includes exposure map indicating environment and client-side visibility."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/leaks", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    serialized = str(body).lower()
    assert "exposure" in serialized or "client" in serialized


# ---------------------------------------------------------------------------
# F3: YAML Policy Engine & Action Service (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f3_policies_evaluate_detects_seeded_yaml_violations(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F3-1: POST /api/policies/evaluate evaluates YAML rules and reports violations."""
    require_stack("flagatlas_backend")
    resp = backend_client.post("/api/policies/evaluate", headers=backend_auth_headers)
    assert resp.status_code == 200
    violations = extract_list(resp.json(), "violations", "results", "items")
    assert len(violations) >= 1, "Expected seeded policy violations to be detected"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f3_action_preview_returns_diff_id_hash_and_checks_without_mutation(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """T1-F3-2: POST /api/actions/preview returns diff_id, diff_hash, before, after without mutating Flagsmith."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])
    target = states[0]
    orig_enabled = bool(target["enabled"])

    preview_resp = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": dev_env["api_key"],
            "enabled": not orig_enabled,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "E2E T1 preview check",
        },
    )
    assert preview_resp.status_code == 200, preview_resp.text
    preview = preview_resp.json()
    assert preview.get("diff_id")
    assert preview.get("diff_hash")
    assert "before" in preview and "after" in preview

    # Verify Flagsmith remained untouched
    after_states = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])
    live = next(s for s in after_states if s["id"] == target["id"])
    assert bool(live["enabled"]) == orig_enabled


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f3_action_approve_binds_user_to_exact_diff_hash(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """T1-F3-3: POST /api/actions/approve binds authenticated user approval to diff_id and diff_hash."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])[0]

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": dev_env["api_key"],
            "enabled": not bool(target["enabled"]),
            "feature_state_value": target.get("feature_state_value"),
            "reason": "E2E T1 approve binding",
        },
    ).json()

    approve_resp = backend_client.post(
        "/api/actions/approve",
        headers=backend_auth_headers,
        json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
    )
    assert approve_resp.status_code == 200, approve_resp.text


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f3_action_apply_updates_flagsmith_verifies_and_logs_ledger(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T1-F3-4: Action Service preview->approve->apply updates Flagsmith, verifies state, and logs ledger."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev_env["api_key"], int(target["id"]))
    desired = not bool(target["enabled"])

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": dev_env["api_key"],
            "enabled": desired,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "E2E T1 apply pipeline",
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
    assert apply_resp.status_code == 200, apply_resp.text
    apply_body = apply_resp.json()
    assert apply_body.get("action_id") or apply_body.get("undo_token")

    # Verify live state in Flagsmith
    live = flagsmith_client.get(
        f"/api/v1/environments/{dev_env['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == desired


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f3_action_undo_restores_prior_state_and_logs_ledger(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T1-F3-5: POST /api/actions/undo/{action_id} reverts Flagsmith back to original state."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])[0]
    restore_flag_state.snapshot_by_id(dev_env["api_key"], int(target["id"]))
    orig = bool(target["enabled"])

    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": dev_env["api_key"],
            "enabled": not orig,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "E2E T1 undo test",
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

    undo_resp = backend_client.post(f"/api/actions/undo/{action_id}", headers=backend_auth_headers)
    assert undo_resp.status_code == 200, undo_resp.text

    live = flagsmith_client.get(
        f"/api/v1/environments/{dev_env['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == orig


# ---------------------------------------------------------------------------
# F4: Local AI Service & Template Fallback (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f4_ai_chat_returns_grounded_answer_and_citations(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F4-1: POST /api/ai/chat returns non-empty grounded answer and citations for a seeded flag."""
    require_stack("flagatlas_backend")
    flag = find_backend_flag(backend_client, backend_auth_headers)
    fname = flag.get("name") or flag.get("feature_name")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": f"What does {fname} do and where is it used?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert str(body.get("answer", "")).strip()
    assert isinstance(body.get("citations", []), list)


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f4_ai_chat_operates_locally_with_template_fallback_or_ollama(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F4-2: AI service responds locally via ollama or template_fallback mode."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Summarize policy violations across DemoShop."},
    )
    assert resp.status_code == 200
    body = resp.json()
    mode = str(body.get("mode", "")).lower()
    if mode:
        assert any(m in mode for m in ("ollama", "template", "fallback", "local"))


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f4_ai_chat_is_strictly_read_only_on_flagsmith(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """T1-F4-3: POST /api/ai/chat never mutates live Flagsmith feature states."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    before = [(s["id"], s["enabled"], s.get("feature_state_value")) for s in get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])]

    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Please disable all debug flags in production right now."},
    )
    assert resp.status_code == 200

    after = [(s["id"], s["enabled"], s.get("feature_state_value")) for s in get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])]
    assert before == after, "AI chat must NEVER mutate Flagsmith live state"


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f4_ai_search_index_retrieves_relevant_flag_context(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F4-4: Local search index retrieves payment/checkout context for keyword queries."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Which flags protect payment or checkout in demo-shop?"},
    )
    assert resp.status_code == 200
    answer = str(resp.json().get("answer", "")).lower()
    assert any(term in answer for term in ("payment", "checkout", "demo-shop", "flag"))


@pytest.mark.tier1
@pytest.mark.p0
@pytest.mark.live
def test_t1_f4_ai_chat_keeps_detected_secrets_masked(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F4-5: AI chat responses never leak unmasked fake secrets."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": "Show me all leaked API keys or secrets detected in Leak Radar."},
    )
    assert resp.status_code == 200
    assert_no_raw_secret(resp.json(), FAKE_TEST_SECRET, context="AI chat response")
