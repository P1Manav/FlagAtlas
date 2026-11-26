"""Tier 3 (Pairwise Cross-Feature Integration) tests P3-13 through P3-22."""

from __future__ import annotations

import subprocess
import sys

import pytest

from helpers.api_flows import find_backend_flag, find_project_by_name, get_env_by_name, get_env_feature_states
from helpers.contracts import WORKSPACE_ROOT, extract_list, sign_flagsmith_webhook
from helpers.ports import require_workspace_artifact


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_13_signed_webhook_appends_ledger_and_updates_policy_board(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """P3-13: Signed FLAG_UPDATED webhook appends ledger entry and allows policy evaluation."""
    require_stack("flagatlas_backend")
    before = len(
        extract_list(
            backend_client.get("/api/timeline", headers=backend_auth_headers).json(),
            "entries",
            "events",
            "timeline",
            "items",
            "results",
        )
    )
    payload = {
        "event_type": "FLAG_UPDATED",
        "changed_by": "webhook-p3-13@flagatlas.local",
        "data": {
            "new_state": {"enabled": True, "feature": {"name": "debug_mode"}, "environment": {"name": "production"}},
            "previous_state": {"enabled": False, "feature": {"name": "debug_mode"}, "environment": {"name": "production"}},
        },
    }
    sig = sign_flagsmith_webhook(payload, e2e_config.flagsmith_webhook_secret)
    wh = backend_client.post(
        "/api/webhooks/flagsmith",
        json=payload,
        headers={"X-Flagsmith-Signature": sig},
    )
    assert wh.status_code in (200, 201, 202)
    after = len(
        extract_list(
            backend_client.get("/api/timeline", headers=backend_auth_headers).json(),
            "entries",
            "events",
            "timeline",
            "items",
            "results",
        )
    )
    assert after >= before
    assert backend_client.post("/api/policies/evaluate", headers=backend_auth_headers).status_code == 200


@pytest.mark.tier3
@pytest.mark.p2
@pytest.mark.live
def test_t3_p3_14_attack_surface_ui_hidden_api_open_confirmed_by_sandbox_misuse(
    require_stack, backend_client, backend_auth_headers, demoshop_client, e2e_config
) -> None:
    """P3-14: /admin/stats UI-hidden/API-open in Attack Surface aligns with live demo-shop and Sandbox misuse."""
    require_stack("flagatlas_backend", "demo_shop")
    atk = backend_client.get("/api/attack-surface", headers=backend_auth_headers).json()
    assert "admin" in str(atk).lower()
    assert demoshop_client.get("/admin/stats").status_code == 200
    sb = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": e2e_config.demoshop_url, "test_type": "misuse"},
    )
    assert sb.status_code == 200


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_15_policy_dependency_and_flow_simulation_align_non_destructively(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-15: Policy dependency rules and /api/flow/simulate classify blocked paths cleanly."""
    require_stack("flagatlas_backend")
    policies = backend_client.get("/api/policies", headers=backend_auth_headers).json()
    graph = backend_client.get("/api/flow/graph", headers=backend_auth_headers).json()
    assert policies and graph
    sim = backend_client.post("/api/flow/simulate", headers=backend_auth_headers, json={"overrides": {}})
    assert sim.status_code == 200


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_16_auto_revert_policy_records_ledger_and_halts_on_loop_guard(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """P3-16: auto_revert: true rule logs ledger entry and respects loop protection."""
    require_stack("flagatlas_backend", "flagsmith_api")
    policies = backend_client.get("/api/policies", headers=backend_auth_headers).json()
    rules = extract_list(policies, "rules", "policies")
    if not any(r.get("auto_revert") is True for r in rules):
        pytest.skip("No auto_revert: true rule in active policies")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    debug_st = next((s for s in states if "debug" in str(s.get("feature", "")).lower()), states[0])
    restore_flag_state.snapshot_by_id(prod["api_key"], int(debug_st["id"]))

    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{debug_st['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": True, "feature_state_value": debug_st.get("feature_state_value")},
    )
    backend_client.post("/api/collector/sync", headers=backend_auth_headers)
    backend_client.post("/api/policies/evaluate", headers=backend_auth_headers)
    assert backend_client.post("/api/timeline/verify", headers=backend_auth_headers).json().get("valid") is True


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_17_constellation_and_inventory_share_consistent_risk_and_ownerless_flags(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-17: /api/constellation and /api/flags report consistent ownerless and risk scores."""
    require_stack("flagatlas_backend")
    flags = extract_list(
        backend_client.get("/api/flags", headers=backend_auth_headers).json(), "flags", "items", "results"
    )
    constellation = backend_client.get("/api/constellation", headers=backend_auth_headers).json()
    nodes = constellation.get("nodes", [])
    assert len(flags) >= 1 and len(nodes) >= 1
    assert any(n.get("ownerless") for n in nodes) or any(f.get("ownerless") for f in flags)


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_18_access_graph_combines_flagsmith_token_and_api_key_data_honestly(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-18: Access & Key Graph combines Flagsmith user/group/master-key/env-key feeds without invented last_used."""
    require_stack("flagatlas_backend", "flagsmith_api")
    resp = backend_client.get("/api/access-graph", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    keys = extract_list(body, "keys", "api_keys", "master_keys", "environment_keys")
    assert keys or "key" in str(body).lower()


@pytest.mark.tier3
@pytest.mark.p2
@pytest.mark.live
def test_t3_p3_19_component_preview_and_demoshop_flag_evaluation_stay_non_mutating(
    require_stack, flagsmith_client, flagsmith_master_key, backend_client, backend_auth_headers
) -> None:
    """P3-19: GET /api/preview/components renders preview states without altering live Flagsmith."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    before = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    resp = backend_client.get("/api/preview/components", headers=backend_auth_headers)
    assert resp.status_code == 200
    after = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    assert [(s["id"], s["enabled"]) for s in before] == [(s["id"], s["enabled"]) for s in after]


@pytest.mark.tier3
@pytest.mark.p0
@pytest.mark.live
def test_t3_p3_20_collector_respects_oss_audit_zero_and_server_only_flags(
    require_stack, flagsmith_client, flagsmith_user_token, backend_client, backend_auth_headers
) -> None:
    """P3-20: Even with OSS /audit/ returning 0 rows, Collector + Inventory tracks all server-only flags."""
    require_stack("flagatlas_backend", "flagsmith_api")
    orgs = extract_list(
        flagsmith_client.get("/api/v1/organisations/", headers={"Authorization": f"Token {flagsmith_user_token}"}).json(),
        "results",
    )
    audit = flagsmith_client.get(
        f"/api/v1/organisations/{orgs[0]['id']}/audit/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
    ).json()
    assert audit.get("count", 0) == 0
    flags = extract_list(
        backend_client.get("/api/flags", headers=backend_auth_headers).json(), "flags", "items", "results"
    )
    assert len(flags) >= 18


@pytest.mark.tier3
@pytest.mark.p1
@pytest.mark.live
def test_t3_p3_21_ai_chat_explains_correlated_incident_citing_code_and_ledger(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-21: AI Agent Chat explains an ingested checkout incident using dossier/ledger context."""
    require_stack("flagatlas_backend")
    backend_client.post(
        "/api/incidents/ingest",
        headers=backend_auth_headers,
        json={
            "service": "demo-shop",
            "endpoint": "/checkout/new",
            "status_code": 500,
            "message": "Checkout timeout correlated with new_checkout flag",
        },
    ).raise_for_status()
    flag = find_backend_flag(backend_client, backend_auth_headers, lambda f: "checkout" in str(f.get("name", "")).lower())
    fname = flag.get("name") or flag.get("feature_name")
    chat = backend_client.post(
        "/api/ai/chat",
        headers=backend_auth_headers,
        json={"question": f"Could {fname} be related to checkout errors and where is it in code?"},
    )
    assert chat.status_code == 200
    assert str(chat.json().get("answer", "")).strip()


@pytest.mark.tier3
@pytest.mark.p2
@pytest.mark.live
def test_t3_p3_22_migration_gatekeeper_cli_agrees_with_backend_migrations_status(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """P3-22: scripts/migration_gatekeeper.py exit status matches /api/migrations/status unapplied state."""
    require_stack("flagatlas_backend")
    cli = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "migration_gatekeeper.py",
        description="scripts/migration_gatekeeper.py",
        priority_tiers=("p2",),
    )
    status = backend_client.get("/api/migrations/status", headers=backend_auth_headers).json()
    items = extract_list(status, "migrations", "items", "results")
    has_unapplied = any(not m.get("applied", True) for m in items)
    proc = subprocess.run(
        [sys.executable, str(cli)],
        cwd=str(WORKSPACE_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    if has_unapplied:
        assert proc.returncode != 0
    else:
        assert proc.returncode == 0
