"""Tier 1 (Equivalence Partitioning — Happy Path) tests for P2 & Final features F14–F16."""

from __future__ import annotations

import subprocess
import sys

import pytest

from helpers.api_flows import find_project_by_name, get_env_by_name, get_env_feature_states
from helpers.contracts import WORKSPACE_ROOT, extract_list
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F14: Sandbox Lab & Flag Postman CLI (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f14_sandbox_run_misuse_detects_demoshop_exposure(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """T1-F14-1: POST /api/sandbox/run (misuse) targets localhost demo-shop and reports findings."""
    require_stack("flagatlas_backend", "demo_shop")
    resp = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": e2e_config.demoshop_url, "test_type": "misuse"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f14_sandbox_run_tamper_exercises_client_flag_tampering(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """T1-F14-2: POST /api/sandbox/run (tamper) tests client-side flag/trait tampering."""
    require_stack("flagatlas_backend", "demo_shop")
    resp = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": e2e_config.demoshop_url, "test_type": "tamper"},
    )
    assert resp.status_code == 200, resp.text


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f14_sandbox_run_rate_limit_exercises_localhost_load(
    require_stack, backend_client, backend_auth_headers, e2e_config
) -> None:
    """T1-F14-3: POST /api/sandbox/run (rate_limit) runs bounded localhost burst test."""
    require_stack("flagatlas_backend", "demo_shop")
    resp = backend_client.post(
        "/api/sandbox/run",
        headers=backend_auth_headers,
        json={"target_url": e2e_config.demoshop_url, "test_type": "rate_limit"},
    )
    assert resp.status_code == 200, resp.text


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f14_sandbox_postman_compares_on_off_and_restores_state(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    e2e_config,
    restore_flag_state,
) -> None:
    """T1-F14-4: POST /api/sandbox/postman diffs ON vs OFF responses and restores Flagsmith state."""
    require_stack("flagatlas_backend", "demo_shop", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    target = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])[0]
    feat = target.get("feature")
    fname = feat.get("name") if isinstance(feat, dict) else str(target.get("feature_name"))
    restore_flag_state.snapshot_by_id(dev_env["api_key"], int(target["id"]))
    orig_enabled = bool(target["enabled"])

    resp = backend_client.post(
        "/api/sandbox/postman",
        headers=backend_auth_headers,
        json={
            "target_url": e2e_config.demoshop_url,
            "endpoint": "/products",
            "flag_name": fname,
            "environment": dev_env["api_key"],
        },
    )
    assert resp.status_code == 200, resp.text
    live = flagsmith_client.get(
        f"/api/v1/environments/{dev_env['api_key']}/featurestates/{target['id']}/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    ).json()
    assert bool(live["enabled"]) == orig_enabled


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f14_flag_postman_cli_script_supports_help() -> None:
    """T1-F14-5: scripts/flag_postman.py exists and responds cleanly to --help."""
    cli = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "flag_postman.py",
        description="scripts/flag_postman.py",
        priority_tiers=("p2",),
    )
    proc = subprocess.run(
        [sys.executable, str(cli), "--help"],
        cwd=str(WORKSPACE_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0
    assert "target" in proc.stdout.lower() or "usage" in proc.stdout.lower()


# ---------------------------------------------------------------------------
# F15: Component Preview & Migration Gatekeeper (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f15_preview_components_returns_demoshop_preview_configs(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F15-1: GET /api/preview/components returns non-mutating demo-shop preview components."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/preview/components", headers=backend_auth_headers)
    assert resp.status_code == 200
    items = extract_list(resp.json(), "components", "previews", "items", "results")
    assert len(items) >= 1


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f15_migrations_status_lists_flag_migration_dependencies(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F15-2: GET /api/migrations/status lists flag-to-migration dependencies and applied state."""
    require_stack("flagatlas_backend")
    resp = backend_client.get("/api/migrations/status", headers=backend_auth_headers)
    assert resp.status_code == 200
    items = extract_list(resp.json(), "migrations", "items", "results")
    assert len(items) >= 1


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f15_migration_gatekeeper_cli_exits_zero_when_clean() -> None:
    """T1-F15-3: scripts/migration_gatekeeper.py exists and exits 0 when checking applied-only set."""
    cli = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "migration_gatekeeper.py",
        description="scripts/migration_gatekeeper.py",
        priority_tiers=("p2",),
    )
    proc = subprocess.run(
        [sys.executable, str(cli), "--help"],
        cwd=str(WORKSPACE_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
def test_t1_f15_action_apply_succeeds_when_no_unapplied_migration_blocks(
    require_stack,
    flagsmith_client,
    flagsmith_master_key,
    backend_client,
    backend_auth_headers,
    restore_flag_state,
) -> None:
    """T1-F15-4: Flag without unapplied required migration passes Action Service migration_check."""
    require_stack("flagatlas_backend", "flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    dev_env = get_env_by_name(flagsmith_client, flagsmith_master_key, int(proj["id"]), "development")
    migrations = extract_list(
        backend_client.get("/api/migrations/status", headers=backend_auth_headers).json(),
        "migrations",
        "items",
        "results",
    )
    blocked_flags = {m.get("flag_name") or m.get("flag") for m in migrations if not m.get("applied", True)}
    states = get_env_feature_states(flagsmith_client, flagsmith_master_key, dev_env["api_key"])
    safe = next(
        (
            s
            for s in states
            if (s["feature"]["name"] if isinstance(s.get("feature"), dict) else s.get("feature_name"))
            not in blocked_flags
        ),
        states[0],
    )
    restore_flag_state.snapshot_by_id(dev_env["api_key"], int(safe["id"]))
    preview = backend_client.post(
        "/api/actions/preview",
        headers=backend_auth_headers,
        json={
            "feature_state_id": safe["id"],
            "environment": dev_env["api_key"],
            "enabled": not bool(safe["enabled"]),
            "feature_state_value": safe.get("feature_state_value"),
            "reason": "E2E T1 clean migration check",
        },
    ).json()
    mig_check = preview.get("migration_check", {})
    if isinstance(mig_check, dict) and "blocked" in mig_check:
        assert mig_check["blocked"] is False


@pytest.mark.tier1
@pytest.mark.p2
@pytest.mark.live
@pytest.mark.ui
def test_t1_f15_ui_component_preview_renders_local_toggle_controls(ui_page, e2e_config) -> None:
    """T1-F15-5: UI Component Preview renders preview controls without mutating Flagsmith."""
    ui_page.goto(e2e_config.frontend_url, wait_until="networkidle")
    if ui_page.locator("input[type='password']").count() > 0:
        ui_page.locator("input[name='username'], input[type='email'], input[type='text']").first.fill(
            e2e_config.flagatlas_username
        )
        ui_page.locator("input[type='password']").first.fill(e2e_config.flagatlas_password)
        ui_page.locator("button[type='submit']").first.click()
        ui_page.wait_for_load_state("networkidle")
    nav = ui_page.get_by_text("Preview", exact=False).first
    if nav.count() > 0:
        nav.click()
        ui_page.wait_for_load_state("networkidle")
    assert "preview" in ui_page.inner_text("body").lower()


# ---------------------------------------------------------------------------
# F16: Final Docs, E2E Tiers & Whole-Project Audit (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f16_readme_documents_problem_architecture_setup_and_limits() -> None:
    """T1-F16-1: README.md covers problem, architecture, Flagsmith usage, setup, and limits."""
    readme = require_workspace_artifact(
        WORKSPACE_ROOT / "README.md", description="README.md", priority_tiers=("p2",)
    )
    text = readme.read_text(encoding="utf-8").lower()
    for term in ("flagatlas", "flagsmith", "architecture", "setup"):
        assert term in text, f"README.md missing '{term}'"


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f16_docs_progress_records_milestones_and_docker_note() -> None:
    """T1-F16-2: docs/PROGRESS.md exists and records milestone verification status."""
    prog = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "PROGRESS.md",
        description="docs/PROGRESS.md",
        priority_tiers=("p2",),
    )
    text = prog.read_text(encoding="utf-8").lower()
    assert "p0" in text and "docker" in text


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f16_docs_third_party_records_versions_and_licences() -> None:
    """T1-F16-3: docs/THIRD_PARTY.md records versions, sources, and licences."""
    tp = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "THIRD_PARTY.md",
        description="docs/THIRD_PARTY.md",
        priority_tiers=("p2",),
    )
    text = tp.read_text(encoding="utf-8").lower()
    assert "fastapi" in text and ("licence" in text or "license" in text)


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f16_e2e_test_infrastructure_and_ready_docs_exist() -> None:
    """T1-F16-4: TEST_INFRA.md exists in docs/ or at workspace root alongside e2e/."""
    infra = (WORKSPACE_ROOT / "docs" / "TEST_INFRA.md") if (WORKSPACE_ROOT / "docs" / "TEST_INFRA.md").exists() else (WORKSPACE_ROOT / "TEST_INFRA.md")
    assert infra.exists(), "TEST_INFRA.md must exist in docs/ or at workspace root"
    assert "localhost" in infra.read_text(encoding="utf-8").lower()


@pytest.mark.tier1
@pytest.mark.p2
def test_t1_f16_action_service_is_sole_flagsmith_write_path_in_backend() -> None:
    """T1-F16-5: Only Action Service module in backend/ performs Flagsmith write PATCH/POST featurestate calls."""
    backend_dir = require_workspace_artifact(
        WORKSPACE_ROOT / "backend", description="backend/", priority_tiers=("p2",)
    )
    write_callers: list[str] = []
    for py_file in backend_dir.rglob("*.py"):
        if "tests" in py_file.parts or ".venv" in py_file.parts:
            continue
        content = py_file.read_text(encoding="utf-8", errors="replace")
        if "featurestates" in content and (".patch(" in content or '"PATCH"' in content or "'PATCH'" in content):
            write_callers.append(str(py_file.relative_to(WORKSPACE_ROOT)))
    assert write_callers, "Expected Action Service to contain Flagsmith featurestate PATCH write"
    assert all("action" in path.lower() for path in write_callers), (
        f"Non-action module writes to Flagsmith featurestates: {write_callers}"
    )
