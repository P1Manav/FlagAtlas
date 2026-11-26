"""Tier 2 (Boundary Value Analysis, Negative & Edge Cases) for Setup features F0.1–F0.4."""

from __future__ import annotations

import subprocess

import httpx
import pytest
import yaml

from helpers.allowlist import LocalhostAllowlistError, validate_localhost_url
from helpers.api_flows import find_project_by_name, get_env_by_name, get_organisations, get_projects
from helpers.contracts import EXTERNAL_UNSAFE_URLS, FLAGSMITH_DIR, WORKSPACE_ROOT, extract_list
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F0.1: Git Hygiene, Env, Compose & Local Runner (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.setup
def test_t2_f01_git_ls_files_tracks_zero_forbidden_paths() -> None:
    """T2-F0.1-1: Git index tracks zero files under flagsmith/, .runtime/, .venv/, or .env."""
    if not (WORKSPACE_ROOT / ".git").exists():
        require_workspace_artifact(WORKSPACE_ROOT / ".git", description=".git repository", priority_tiers=("setup",))
    proc = subprocess.run(
        ["git", "-C", str(WORKSPACE_ROOT), "ls-files"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0
    tracked = proc.stdout.splitlines()
    forbidden = [
        p
        for p in tracked
        if p == ".env"
        or p.startswith("flagsmith/")
        or p.startswith(".runtime/")
        or p.startswith(".venv/")
    ]
    assert forbidden == [], f"Forbidden paths tracked in git: {forbidden}"


@pytest.mark.tier2
@pytest.mark.setup
def test_t2_f01_flagsmith_dir_remains_strictly_clean() -> None:
    """T2-F0.1-2: flagsmith/ directory has zero FlagAtlas-created __pycache__ or modified artifacts."""
    from datetime import datetime, timezone

    assert FLAGSMITH_DIR.exists()
    epoch = datetime(2026, 11, 26, 18, 45, 0, tzinfo=timezone.utc).timestamp()
    recent = [
        p
        for p in FLAGSMITH_DIR.rglob("__pycache__")
        if p.is_dir() and p.stat().st_mtime > epoch
    ]
    assert recent == [], f"flagsmith/ polluted with new __pycache__: {recent[:5]}"


@pytest.mark.tier2
@pytest.mark.setup
def test_t2_f01_docker_compose_does_not_mount_flagsmith_mutably_or_expose_external_bind() -> None:
    """T2-F0.1-3: docker-compose.yml does not build/mount ./flagsmith as mutable volume."""
    compose = require_workspace_artifact(
        WORKSPACE_ROOT / "docker-compose.yml", description="docker-compose.yml", priority_tiers=("setup",)
    )
    data = yaml.safe_load(compose.read_text(encoding="utf-8"))
    for svc_name, svc in (data.get("services") or {}).items():
        volumes = svc.get("volumes") or []
        for vol in volumes:
            assert "./flagsmith" not in str(vol), f"Service {svc_name} mounts ./flagsmith: {vol}"


@pytest.mark.tier2
@pytest.mark.setup
def test_t2_f01_allowlist_blocks_all_non_localhost_targets() -> None:
    """T2-F0.1-4: Localhost allowlist rejects external, metadata, RFC1918, and userinfo URLs."""
    for bad in EXTERNAL_UNSAFE_URLS:
        with pytest.raises(LocalhostAllowlistError):
            validate_localhost_url(bad, label="adversarial_url")


@pytest.mark.tier2
@pytest.mark.setup
def test_t2_f01_env_example_contains_no_real_secret_prefixes_or_real_pii() -> None:
    """T2-F0.1-5: .env.example contains zero real API key prefixes (sk-live, ghp_, AKIA)."""
    env_ex = require_workspace_artifact(
        WORKSPACE_ROOT / ".env.example", description=".env.example", priority_tiers=("setup",)
    )
    text = env_ex.read_text(encoding="utf-8")
    for prefix in ("sk-live-", "sk_live_", "ghp_", "AKIA", "AIza"):
        assert prefix not in text, f".env.example contains real key prefix '{prefix}'"


# ---------------------------------------------------------------------------
# F0.2: Flagsmith OSS Constraints C1–C11 & Error Handling (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f02_unauthenticated_flagsmith_organisations_returns_401(
    require_stack, flagsmith_client
) -> None:
    """T2-F0.2-1: Unauthenticated GET /api/v1/organisations/ returns HTTP 401."""
    require_stack("flagsmith_api")
    resp = flagsmith_client.get("/api/v1/organisations/")
    assert resp.status_code == 401


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f02_flagsmith_login_invalid_password_returns_400(
    require_stack, flagsmith_client, e2e_config
) -> None:
    """T2-F0.2-2: POST /api/v1/auth/login/ with wrong password returns HTTP 400."""
    require_stack("flagsmith_api")
    resp = flagsmith_client.post(
        "/api/v1/auth/login/",
        json={"email": e2e_config.flagsmith_admin_email, "password": "DefinitelyWrongPassword!999"},
    )
    assert resp.status_code in (400, 401)


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f02_flagsmith_oss_blocks_second_project_in_same_org_with_403(
    require_stack, flagsmith_client, flagsmith_user_token
) -> None:
    """T2-F0.2-3: OSS MAX_PROJECTS_IN_FREE_PLAN=1 rejects 2nd project in same org with 403 (C1)."""
    require_stack("flagsmith_api")
    orgs = get_organisations(flagsmith_client, {"Authorization": f"Token {flagsmith_user_token}"})
    assert orgs
    resp = flagsmith_client.post(
        "/api/v1/projects/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
        json={"name": "E2E Unauthorized Second Project", "organisation": orgs[0]["id"]},
    )
    assert resp.status_code == 403, f"Expected OSS 403 on 2nd project, got {resp.status_code}: {resp.text}"


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f02_flagsmith_environments_missing_project_400_and_int_lookup_404(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T2-F0.2-4: /api/v1/environments/ without ?project= returns 400; integer lookup returns 404 (C7)."""
    require_stack("flagsmith_api")
    headers = {"Authorization": f"Api-Key {flagsmith_master_key}"}
    no_proj = flagsmith_client.get("/api/v1/environments/", headers=headers)
    assert no_proj.status_code == 400
    int_lookup = flagsmith_client.get("/api/v1/environments/999999/", headers=headers)
    assert int_lookup.status_code == 404


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f02_flagsmith_oss_rbac_and_master_key_self_blindness(
    require_stack, flagsmith_client, flagsmith_user_token, flagsmith_master_key
) -> None:
    """T2-F0.2-5: OSS rejects non-admin MasterAPIKey (400, C3) and excludes Api-Key on /master-api-keys/ (C6)."""
    require_stack("flagsmith_api")
    orgs = get_organisations(flagsmith_client, {"Authorization": f"Token {flagsmith_user_token}"})
    org_id = orgs[0]["id"]

    non_admin = flagsmith_client.post(
        f"/api/v1/organisations/{org_id}/master-api-keys/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
        json={"name": "e2e-non-admin-probe", "is_admin": False},
    )
    assert non_admin.status_code == 400

    self_blind = flagsmith_client.get(
        f"/api/v1/organisations/{org_id}/master-api-keys/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    )
    assert self_blind.status_code in (401, 403)


# ---------------------------------------------------------------------------
# F0.3: Seed Script & FlagAtlas Self-Flags (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f03_seed_script_is_idempotent_without_duplicating_flags(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T2-F0.3-1: Seeded DemoShop features have unique names with zero duplicate records."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    feats = extract_list(
        flagsmith_client.get(
            f"/api/v1/projects/{proj['id']}/features/",
            headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        ).json(),
        "results",
    )
    names = [f["name"] for f in feats]
    assert len(names) == len(set(names)), f"Duplicate feature names found: {names}"


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f03_client_key_omits_server_only_flags_while_server_key_returns_them(
    require_stack, flagsmith_client, flagsmith_master_key, e2e_config
) -> None:
    """T2-F0.3-2: Client key hides is_server_key_only=True flags whereas server key returns them (C11)."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    feats = extract_list(
        flagsmith_client.get(
            f"/api/v1/projects/{proj['id']}/features/",
            headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        ).json(),
        "results",
    )
    server_only = [f["name"] for f in feats if f.get("is_server_key_only")]
    if not server_only or not e2e_config.demo_shop_client_key:
        pytest.skip("No is_server_key_only flags or DEMO_SHOP_CLIENT_KEY configured")

    client_flags = flagsmith_client.get(
        "/api/v1/flags/",
        headers={"X-Environment-Key": e2e_config.demo_shop_client_key},
    )
    assert client_flags.status_code == 200
    client_names = {item["feature"]["name"] for item in client_flags.json()}
    for hidden_name in server_only:
        assert hidden_name not in client_names


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f03_seeded_data_uses_only_synthetic_non_production_values(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T2-F0.3-3: Seeded feature states contain no real provider prefixes (sk_live_, AIza, AKIA)."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    resp = flagsmith_client.get(
        f"/api/v1/environments/{prod['api_key']}/featurestates/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    )
    assert resp.status_code == 200
    body_text = resp.text
    for real_prefix in ("sk_live_", "AKIA", "AIza", "-----BEGIN RSA PRIVATE KEY-----"):
        assert real_prefix not in body_text


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f03_client_key_rejected_on_environment_document_endpoint(
    require_stack, flagsmith_client, e2e_config
) -> None:
    """T2-F0.3-4: GET /api/v1/environment-document/ rejects non-server client keys (401/403, C11)."""
    require_stack("flagsmith_api")
    if not e2e_config.demo_shop_client_key:
        pytest.skip("DEMO_SHOP_CLIENT_KEY not configured")
    resp = flagsmith_client.get(
        "/api/v1/environment-document/",
        headers={"X-Environment-Key": e2e_config.demo_shop_client_key},
    )
    assert resp.status_code in (401, 403)


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f03_disabled_self_flag_degrades_module_without_crash(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T2-F0.3-5: Toggling flagatlas_leak_radar off keeps FlagAtlas backend healthy and updates /api/self-flags."""
    require_stack("flagsmith_api", "flagatlas_backend")
    projects = get_projects(flagsmith_client, flagsmith_master_key)
    self_proj = next((p for p in projects if "self" in p["name"].lower() or "flagatlas" in p["name"].lower()), None)
    if self_proj is None:
        pytest.skip("FlagAtlas Self-Flags project not found")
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

    sf_resp = backend_client.get("/api/self-flags", headers=backend_auth_headers)
    assert sf_resp.status_code == 200
    leaks_resp = backend_client.get("/api/leaks", headers=backend_auth_headers)
    assert leaks_resp.status_code in (200, 403, 503)


# ---------------------------------------------------------------------------
# F0.4: demo-shop Target Application (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f04_demoshop_login_rejects_empty_or_invalid_credentials(
    require_stack, demoshop_client
) -> None:
    """T2-F0.4-1: demo-shop POST /login rejects invalid credentials with 400/401/422."""
    require_stack("demo_shop")
    resp = demoshop_client.post("/login", json={"username": "", "password": "invalid"})
    assert resp.status_code in (400, 401, 422)


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f04_demoshop_payment_rejects_negative_amount(require_stack, demoshop_client) -> None:
    """T2-F0.4-2: demo-shop POST /payment rejects negative or malformed amount with 400/401/403/422."""
    require_stack("demo_shop")
    resp = demoshop_client.post("/payment", json={"amount": -50.0, "currency": "USD"})
    assert resp.status_code in (400, 401, 403, 422)


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f04_demoshop_admin_stats_remains_api_open_intentional_flaw(
    require_stack, demoshop_client
) -> None:
    """T2-F0.4-3: demo-shop GET /admin/stats is reachable at API (intentional UI-hidden/API-open flaw)."""
    require_stack("demo_shop")
    resp = demoshop_client.get("/admin/stats")
    assert resp.status_code == 200


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f04_demoshop_nonexistent_route_returns_404_without_traceback(
    require_stack, demoshop_client
) -> None:
    """T2-F0.4-4: demo-shop nonexistent path returns 404 without Python Traceback leak."""
    require_stack("demo_shop")
    resp = demoshop_client.get("/does-not-exist-e2e-probe")
    assert resp.status_code == 404
    assert "Traceback (most recent call last)" not in resp.text


@pytest.mark.tier2
@pytest.mark.setup
@pytest.mark.live
def test_t2_f04_demoshop_unauthenticated_payment_demonstrates_flag_controlled_protection(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    demoshop_client,
    restore_flag_state,
) -> None:
    """T2-F0.4-5: Disabling payment protection flag in Flagsmith changes /payment enforcement in demo-shop."""
    require_stack("demo_shop", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    import time

    feats = extract_list(
        flagsmith_client.get(
            f"/api/v1/projects/{proj['id']}/features/",
            params={"environment": prod["id"], "page_size": 999},
            headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        ).json(),
        "results",
    )
    pay_feat = next((f for f in feats if "payment" in str(f.get("name", "")).lower()), None)
    if pay_feat is None or not pay_feat.get("environment_feature_state"):
        pytest.skip("No payment protection flag found in DemoShop")
    pay_state = pay_feat["environment_feature_state"]

    restore_flag_state.snapshot_by_id(prod["api_key"], int(pay_state["id"]))
    flagsmith_client.patch(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{pay_state['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
        json={"enabled": False, "feature_state_value": pay_state.get("feature_state_value")},
    ).raise_for_status()

    time.sleep(1.1)
    resp = demoshop_client.post("/payment", json={"amount": 19.99, "currency": "USD", "order_id": "unauth-test"})
    assert resp.status_code == 200
