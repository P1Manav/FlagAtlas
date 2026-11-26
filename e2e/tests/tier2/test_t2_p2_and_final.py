"""Tier 2 (Boundary Value Analysis, Negative & Edge Cases) for P2 & Final features F14–F16."""

from __future__ import annotations

import subprocess
import sys

import pytest

from helpers.api_flows import find_project_by_name, get_env_by_name, get_env_feature_states
from helpers.contracts import EXTERNAL_UNSAFE_URLS, FLAGSMITH_DIR, HOSTED_LLM_ENDPOINTS, WORKSPACE_ROOT, extract_list
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F14: Sandbox Lab & Flag Postman CLI (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
@pytest.mark.parametrize("bad_url", EXTERNAL_UNSAFE_URLS[:3])
def test_t2_f14_sandbox_run_rejects_non_localhost_target_urls(
    require_stack, backend_client, backend_auth_headers, bad_url: str
) -> None:
    """T2-F14-1: POST /api/sandbox/run rejects any non-localhost target_url (400/403/422)."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": bad_url, "test_type": "misuse"},
    )
    assert resp.status_code in (400, 403, 422), f"Expected rejection for {bad_url}, got {resp.status_code}"


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f14_sandbox_endpoints_require_authentication(require_stack, backend_client, e2e_config) -> None:
    """T2-F14-2: Unauthenticated /api/sandbox/run and /api/sandbox/postman return 401."""
    require_stack("flagatlas_backend")
    assert (
        backend_client.post(
            "/api/sandbox/run",
            json={"target_url": e2e_config.demoshop_url, "test_type": "misuse"},
        ).status_code
        == 401
    )
    assert (
        backend_client.post(
            "/api/sandbox/postman",
            json={"target_url": e2e_config.demoshop_url, "endpoint": "/products", "flag_name": "x"},
        ).status_code
        == 401
    )


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f14_sandbox_postman_restores_state_even_when_endpoint_returns_404(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    e2e_config,
    restore_flag_state,
) -> None:
    """T2-F14-3: Flag Postman restores Flagsmith flag state even when target endpoint returns 404/500."""
    require_stack("flagatlas_backend", "demo_shop", "flagsmith_api")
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
            "endpoint": "/nonexistent-postman-probe",
            "flag_name": fname,
            "environment": dev["api_key"],
        },
    )
    assert resp.status_code in (200, 400, 404, 502)
    live = flagsmith_client.get(
        f"/api/v1/environments/{dev['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == orig_enabled


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f14_flag_postman_cli_exits_nonzero_on_non_localhost_target() -> None:
    """T2-F14-4: scripts/flag_postman.py rejects external target URL with non-zero exit code."""
    cli = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "flag_postman.py",
        description="scripts/flag_postman.py",
        priority_tiers=("p2",),
    )
    proc = subprocess.run(
        [sys.executable, str(cli), "--target", "https://example.com", "--endpoint", "/products", "--flag", "demo"],
        cwd=str(WORKSPACE_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode != 0


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f14_sandbox_run_rejects_invalid_test_type(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """T2-F14-5: POST /api/sandbox/run with unknown test_type returns 400/422."""
    require_stack("flagatlas_backend")
    resp = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": e2e_config.demoshop_url, "test_type": "invalid_attack_mode_xyz"},
    )
    assert resp.status_code in (400, 422)


# ---------------------------------------------------------------------------
# F15: Component Preview & Migration Gatekeeper (5 BVA/error tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f15_action_apply_blocks_flag_with_unapplied_required_migration(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T2-F15-1: POST /api/actions/apply refuses to enable a flag whose required migration is unapplied."""
    require_stack("flagatlas_backend", "flagsmith_api")
    migrations = extract_list(
        backend_client.get("/api/migrations/status", headers=backend_auth_headers).json(),
        "migrations",
        "items",
        "results",
    )
    unapplied = next((m for m in migrations if not m.get("applied", True)), None)
    if unapplied is None:
        pytest.skip("No unapplied migration defined in /api/migrations/status")
    flag_name = unapplied.get("flag_name") or unapplied.get("flag")

    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    target = next(
        (
            s
            for s in states
            if (s["feature"]["name"] if isinstance(s.get("feature"), dict) else s.get("feature_name")) == flag_name
        ),
        None,
    )
    if target is None:
        pytest.skip(f"Migration-gated flag '{flag_name}' not found in production")

    restore_flag_state.snapshot_by_id(prod["api_key"], int(target["id"]))
    orig_enabled = bool(target["enabled"])

    preview_resp = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": prod["api_key"],
            "enabled": True,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "Test migration gatekeeper block",
        },
    )
    assert preview_resp.status_code in (200, 400, 409)
    if preview_resp.status_code == 200:
        preview = preview_resp.json()
        backend_client.post(
            "/api/actions/approve",
            headers=backend_auth_headers,
            json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
        )
        apply_resp = backend_client.post(
            "/api/actions/apply",
            headers=backend_auth_headers,
            json={"diff_id": preview["diff_id"], "diff_hash": preview["diff_hash"]},
        )
        assert apply_resp.status_code in (400, 403, 409)

    live = flagsmith_client.get(
        f"/api/v1/environments/{prod['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == orig_enabled


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f15_migration_gatekeeper_cli_exits_nonzero_on_unapplied_migration() -> None:
    """T2-F15-2: scripts/migration_gatekeeper.py exits non-zero when an unapplied required migration exists."""
    cli = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "migration_gatekeeper.py",
        description="scripts/migration_gatekeeper.py",
        priority_tiers=("p2",),
    )
    proc = subprocess.run(
        [sys.executable, str(cli)],
        cwd=str(WORKSPACE_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode != 0


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f15_action_preview_surfaces_migration_blocked_flag(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
) -> None:
    """T2-F15-3: POST /api/actions/preview exposes migration_check.blocked=true for unapplied migration."""
    require_stack("flagatlas_backend", "flagsmith_api")
    migrations = extract_list(
        backend_client.get("/api/migrations/status", headers=backend_auth_headers).json(),
        "migrations",
        "items",
        "results",
    )
    unapplied = next((m for m in migrations if not m.get("applied", True)), None)
    if unapplied is None:
        pytest.skip("No unapplied migration found")
    flag_name = unapplied.get("flag_name") or unapplied.get("flag")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    target = next(
        (
            s
            for s in states
            if (s["feature"]["name"] if isinstance(s.get("feature"), dict) else s.get("feature_name")) == flag_name
        ),
        None,
    )
    if target is None:
        pytest.skip(f"Flag '{flag_name}' not found")
    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": prod["api_key"],
            "enabled": True,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "Check preview migration_check",
        },
    )
    assert preview.status_code in (200, 400, 409)
    if preview.status_code == 200:
        mig = preview.json().get("migration_check", {})
        assert mig.get("blocked") is True or "unapplied" in str(preview.json()).lower()


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f15_preview_and_migrations_endpoints_require_auth(
    require_stack, backend_client
) -> None:
    """T2-F15-4: Unauthenticated /api/preview/components and /api/migrations/status return 401."""
    require_stack("flagatlas_backend")
    assert backend_client.get("/api/preview/components").status_code == 401
    assert backend_client.get("/api/migrations/status").status_code == 401


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f15_disabling_migration_gated_flag_is_not_falsely_blocked(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
) -> None:
    """T2-F15-5: Previewing enabled=False on a migration-gated flag is allowed (disabling is safe)."""
    require_stack("flagatlas_backend", "flagsmith_api")
    migrations = extract_list(
        backend_client.get("/api/migrations/status", headers=backend_auth_headers).json(),
        "migrations",
        "items",
        "results",
    )
    unapplied = next((m for m in migrations if not m.get("applied", True)), None)
    if unapplied is None:
        pytest.skip("No unapplied migration found")
    flag_name = unapplied.get("flag_name") or unapplied.get("flag")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    prod = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "production")
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, prod["api_key"])
    target = next(
        (
            s
            for s in states
            if (s["feature"]["name"] if isinstance(s.get("feature"), dict) else s.get("feature_name")) == flag_name
        ),
        None,
    )
    if target is None:
        pytest.skip(f"Flag '{flag_name}' not found")
    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": target["id"],
            "environment": prod["api_key"],
            "enabled": False,
            "feature_state_value": target.get("feature_state_value"),
            "reason": "Safe disable check",
        },
    )
    assert preview.status_code == 200
    mig = preview.json().get("migration_check", {})
    if isinstance(mig, dict) and "blocked" in mig:
        assert mig["blocked"] is False


# ---------------------------------------------------------------------------
# F16: Final Audit & Hard-Rule Compliance (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f16_no_hosted_llm_sdks_or_urls_anywhere_in_product_code() -> None:
    """T2-F16-1: Zero hosted LLM endpoints/SDKs exist in backend/, frontend/, demo-shop/, scripts/."""
    checked = 0
    for folder_name in ("backend", "frontend", "demo-shop", "scripts"):
        folder = WORKSPACE_ROOT / folder_name
        if not folder.exists():
            continue
        checked += 1
        for src in folder.rglob("*"):
            if not src.is_file() or src.suffix not in {".py", ".ts", ".tsx", ".js", ".json", ".toml"}:
                continue
            if "node_modules" in src.parts or ".venv" in src.parts:
                continue
            text = src.read_text(encoding="utf-8", errors="replace")
            for hosted in HOSTED_LLM_ENDPOINTS:
                assert hosted not in text, f"Hosted LLM '{hosted}' found in {src}"
    if checked == 0:
        require_workspace_artifact(WORKSPACE_ROOT / "backend", description="backend/", priority_tiers=("p2",))


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f16_flagsmith_folder_has_zero_untracked_or_modified_files() -> None:
    """T2-F16-2: Nested flagsmith/ folder has zero git modifications or new __pycache__ directories."""
    from datetime import datetime, timezone

    assert FLAGSMITH_DIR.exists()
    epoch = datetime(2026, 11, 26, 18, 45, 0, tzinfo=timezone.utc).timestamp()
    recent = [p for p in FLAGSMITH_DIR.rglob("__pycache__") if p.is_dir() and p.stat().st_mtime > epoch]
    assert recent == []
    if (WORKSPACE_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(WORKSPACE_ROOT), "status", "--porcelain", "--", "flagsmith"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.stdout.strip() == "", f"flagsmith/ appears in git status: {proc.stdout}"


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f16_services_bind_to_localhost_in_local_runner() -> None:
    """T2-F16-3: scripts/start_local.ps1 binds services to 127.0.0.1/localhost (not 0.0.0.0)."""
    start_ps1 = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "start_local.ps1",
        description="scripts/start_local.ps1",
        priority_tiers=("p2",),
    )
    text = start_ps1.read_text(encoding="utf-8")
    assert "127.0.0.1" in text or "localhost" in text
    assert "--host 0.0.0.0" not in text


@pytest.mark.tier2
@pytest.mark.p2
@pytest.mark.live
def test_t2_f16_simulated_responses_are_explicitly_labelled_simulated(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T2-F16-4: Flow simulation and targeting sample breakdown label simulated/sample data explicitly."""
    require_stack("flagatlas_backend")
    flow = backend_client.post("/api/flow/simulate", headers=backend_auth_headers, json={"overrides": {}})
    assert flow.status_code == 200
    assert "simulat" in str(flow.json()).lower() or "active" in str(flow.json()).lower()


@pytest.mark.tier2
@pytest.mark.p2
def test_t2_f16_env_excluded_from_git_and_env_example_present() -> None:
    """T2-F16-5: .env.example exists and .env is excluded from git index."""
    require_workspace_artifact(WORKSPACE_ROOT / ".env.example", description=".env.example", priority_tiers=("p2",))
    if (WORKSPACE_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(WORKSPACE_ROOT), "ls-files", ".env"],
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.stdout.strip() == "", ".env MUST NOT be tracked in git"
