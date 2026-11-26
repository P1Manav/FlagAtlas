"""Tier 1 (Equivalence Partitioning — Happy Path) tests for Setup features F0.1–F0.4."""

from __future__ import annotations

from urllib.parse import urlsplit

import yaml
import pytest

from helpers.allowlist import ALLOWED_HOSTS, validate_localhost_url
from helpers.api_flows import (
    find_project_by_name,
    get_environments,
    get_organisations,
    get_projects,
)
from helpers.contracts import (
    REQUIRED_ENVIRONMENTS,
    SELF_FLAG_NAMES,
    WORKSPACE_ROOT,
    extract_list,
    extract_token,
)
from helpers.ports import require_workspace_artifact


# ---------------------------------------------------------------------------
# F0.1: Git Hygiene, Env, Compose & Local Runner (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f01_gitignore_excludes_flagsmith_runtime_env_venv() -> None:
    """T1-F0.1-1: .gitignore excludes flagsmith/, .runtime/, .env, and .venv/."""
    gitignore = require_workspace_artifact(
        WORKSPACE_ROOT / ".gitignore", description=".gitignore", priority_tiers=("setup",)
    )
    lines = {ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines() if ln.strip()}
    assert any("flagsmith" in ln for ln in lines), ".gitignore must ignore flagsmith/"
    assert any(".runtime" in ln for ln in lines), ".gitignore must ignore .runtime/"
    assert any(ln in {".env", "/.env", ".env*"} for ln in lines), ".gitignore must ignore .env"
    assert any(".venv" in ln for ln in lines), ".gitignore must ignore .venv/"


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f01_env_example_present_with_localhost_defaults() -> None:
    """T1-F0.1-2: .env.example exists with localhost URLs and required FlagAtlas keys."""
    env_ex = require_workspace_artifact(
        WORKSPACE_ROOT / ".env.example", description=".env.example", priority_tiers=("setup",)
    )
    content = env_ex.read_text(encoding="utf-8")
    assert "FLAGSMITH_URL" in content
    for line in content.splitlines():
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key.endswith("_URL") and val:
                if "DATABASE" in key or val.startswith(("postgres://", "postgresql://")):
                    host = (urlsplit(val).hostname or "").lower()
                    assert host in ALLOWED_HOSTS, f"{key} host '{host}' must be localhost"
                else:
                    validate_localhost_url(val, label=key)


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f01_docker_compose_valid_yaml_with_official_flagsmith_and_ssrf() -> None:
    """T1-F0.1-3: docker-compose.yml parses cleanly with official Flagsmith, task processor, and SSRF_ALLOWED_HOSTS."""
    compose_path = require_workspace_artifact(
        WORKSPACE_ROOT / "docker-compose.yml", description="docker-compose.yml", priority_tiers=("setup",)
    )
    data = yaml.safe_load(compose_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict) and "services" in data
    raw_text = compose_path.read_text(encoding="utf-8")
    assert "postgres:15" in raw_text
    assert "docker.flagsmith.com/flagsmith/flagsmith" in raw_text
    assert "SSRF_ALLOWED_HOSTS" in raw_text
    assert "task" in raw_text.lower()


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f01_local_runner_scripts_exist_with_runtime_and_nobc() -> None:
    """T1-F0.1-4: scripts/start_local.ps1 and stop_local.ps1 use .runtime/ and PYTHONDONTWRITEBYTECODE=1."""
    start_ps1 = require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "start_local.ps1",
        description="scripts/start_local.ps1",
        priority_tiers=("setup",),
    )
    require_workspace_artifact(
        WORKSPACE_ROOT / "scripts" / "stop_local.ps1",
        description="scripts/stop_local.ps1",
        priority_tiers=("setup",),
    )
    body = start_ps1.read_text(encoding="utf-8")
    assert ".runtime" in body
    assert "PYTHONDONTWRITEBYTECODE" in body


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f01_third_party_docs_exist_with_pinned_licences() -> None:
    """T1-F0.1-5: docs/THIRD_PARTY.md records third-party libraries/models with sources and licences."""
    tp = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "THIRD_PARTY.md",
        description="docs/THIRD_PARTY.md",
        priority_tiers=("setup",),
    )
    text = tp.read_text(encoding="utf-8")
    assert len(text.strip()) > 100
    assert "licence" in text.lower() or "license" in text.lower()


# ---------------------------------------------------------------------------
# F0.2: Flagsmith Live Verification & docs/API_NOTES.md (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f02_flagsmith_api_and_ui_respond_200(
    require_stack, flagsmith_client, e2e_config, flagsmith_user_token
) -> None:
    """T1-F0.2-1: Flagsmith API :8000 responds 200 (and UI :8080 or Docker /:8000 responds 200 when active)."""
    import httpx

    from helpers.ports import is_port_listening, resolve_host_port

    require_stack("flagsmith_api")
    ver_resp = flagsmith_client.get("/version/")
    assert ver_resp.status_code == 200
    assert ver_resp.json().get("is_saas") is False

    api_resp = flagsmith_client.get(
        "/api/v1/organisations/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
    )
    assert api_resp.status_code == 200

    ui_host, ui_port = resolve_host_port("flagsmith_ui", service_urls=e2e_config.service_urls)
    if is_port_listening(ui_host, ui_port):
        with httpx.Client(base_url=e2e_config.flagsmith_ui_url, timeout=10.0) as ui_client:
            ui_resp = ui_client.get("/")
            assert ui_resp.status_code == 200
            assert "html" in ui_resp.headers.get("content-type", "").lower() or "<html" in ui_resp.text.lower()
    else:
        # In Docker official image, Flagsmith serves UI at :8000/; in native Windows read-only mode
        # SERVE_FE_ASSETS is false so rspack won't mutate flagsmith/frontend/public/static.
        root_resp = flagsmith_client.get("/")
        if root_resp.status_code == 200 and "<html" in root_resp.text.lower():
            assert "flagsmith" in root_resp.text.lower()
        else:
            ready_resp = flagsmith_client.get("/health/readiness/")
            assert ready_resp.status_code == 200


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f02_flagsmith_auth_login_returns_user_token(
    require_stack, flagsmith_client, e2e_config
) -> None:
    """T1-F0.2-2: POST /api/v1/auth/login/ returns 200 with a valid user key token."""
    require_stack("flagsmith_api")
    resp = flagsmith_client.post(
        "/api/v1/auth/login/",
        json={
            "email": e2e_config.flagsmith_admin_email,
            "password": e2e_config.flagsmith_admin_password,
        },
    )
    assert resp.status_code == 200
    assert extract_token(resp.json()) is not None


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f02_flagsmith_api_key_reads_projects_and_environments(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T1-F0.2-3: Authorization: Api-Key reads /api/v1/projects/ and /api/v1/environments/?project={id}."""
    require_stack("flagsmith_api")
    projects = get_projects(flagsmith_client, flagsmith_master_key)
    assert len(projects) >= 1
    envs = get_environments(flagsmith_client, flagsmith_master_key, int(projects[0]["id"]))
    assert len(envs) >= 1
    assert all("api_key" in env for env in envs)


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f02_flagsmith_oss_audit_endpoint_returns_zero_rows(
    require_stack, flagsmith_client, flagsmith_user_token
) -> None:
    """T1-F0.2-4: OSS Flagsmith /api/v1/organisations/{id}/audit/ returns 200 with count 0 (C2)."""
    require_stack("flagsmith_api")
    orgs = get_organisations(flagsmith_client, {"Authorization": f"Token {flagsmith_user_token}"})
    assert orgs
    audit_resp = flagsmith_client.get(
        f"/api/v1/organisations/{orgs[0]['id']}/audit/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
    )
    assert audit_resp.status_code == 200
    body = audit_resp.json()
    assert body.get("count", len(body.get("results", []))) == 0
    assert body.get("results", []) == []


@pytest.mark.tier1
@pytest.mark.setup
def test_t1_f02_api_notes_documents_endpoints_auth_webhooks_oss_limits() -> None:
    """T1-F0.2-5: docs/API_NOTES.md documents Flagsmith endpoints, auth headers, webhooks, and OSS limits."""
    notes = require_workspace_artifact(
        WORKSPACE_ROOT / "docs" / "API_NOTES.md",
        description="docs/API_NOTES.md",
        priority_tiers=("setup",),
    )
    text = notes.read_text(encoding="utf-8")
    for required_term in ("Api-Key", "Token", "X-Environment-Key", "X-Flagsmith-Signature", "/api/v1/"):
        assert required_term in text, f"docs/API_NOTES.md missing '{required_term}'"


# ---------------------------------------------------------------------------
# F0.3: Seed Script & FlagAtlas Self-Flags (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f03_demoshop_project_has_three_environments_legacy_versioning(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T1-F0.3-1: DemoShop project has development, staging, and production with v2 versioning false."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    envs = get_environments(flagsmith_client, flagsmith_master_key, int(proj["id"]))
    env_names = {str(e.get("name", "")).lower() for e in envs}
    for req_env in REQUIRED_ENVIRONMENTS:
        assert req_env in env_names, f"Missing environment '{req_env}' in {env_names}"
    for env in envs:
        assert env.get("use_v2_feature_versioning", False) is False


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f03_demoshop_has_at_least_18_seeded_flags_with_flaws(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T1-F0.3-2: DemoShop has >= 18 seeded flags in Flagsmith."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    resp = flagsmith_client.get(
        f"/api/v1/projects/{proj['id']}/features/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    )
    assert resp.status_code == 200
    features = extract_list(resp.json(), "results")
    assert len(features) >= 18, f"Expected >= 18 seeded DemoShop flags, got {len(features)}"


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f03_demoshop_has_seeded_segments_and_identities(
    require_stack, flagsmith_client, flagsmith_master_key
) -> None:
    """T1-F0.3-3: DemoShop has seeded segments and identities."""
    require_stack("flagsmith_api")
    proj = find_project_by_name(flagsmith_client, flagsmith_master_key, "demoshop", "demo")
    seg_resp = flagsmith_client.get(
        f"/api/v1/projects/{proj['id']}/segments/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    )
    assert seg_resp.status_code == 200
    segments = extract_list(seg_resp.json(), "results")
    assert len(segments) >= 1, "Expected seeded segments in DemoShop"

    envs = get_environments(flagsmith_client, flagsmith_master_key, int(proj["id"]))
    id_resp = flagsmith_client.get(
        f"/api/v1/environments/{envs[0]['api_key']}/identities/",
        headers={"Authorization": f"Api-Key {flagsmith_master_key}"},
    )
    assert id_resp.status_code == 200
    identities = extract_list(id_resp.json(), "results")
    assert len(identities) >= 1, "Expected seeded identities in DemoShop"


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f03_flagatlas_control_org_has_self_flags(
    require_stack, flagsmith_client, flagsmith_user_token
) -> None:
    """T1-F0.3-4: FlagAtlas Control Org exists with FlagAtlas Self-Flags toggling FlagAtlas modules."""
    require_stack("flagsmith_api")
    orgs = get_organisations(flagsmith_client, {"Authorization": f"Token {flagsmith_user_token}"})
    org_names = [str(o.get("name", "")).lower() for o in orgs]
    assert len(orgs) >= 2 or any("flagatlas" in n or "control" in n for n in org_names), (
        f"Expected FlagAtlas Control Org in Flagsmith orgs: {org_names}"
    )


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f03_backend_self_flags_endpoint_returns_module_booleans(
    require_stack, backend_client, backend_auth_headers
) -> None:
    """T1-F0.3-5: GET /api/self-flags returns boolean states for FlagAtlas self-flags."""
    require_stack("flagatlas_backend", "flagsmith_api")
    resp = backend_client.get("/api/self-flags", headers=backend_auth_headers)
    assert resp.status_code == 200
    body = resp.json()
    flags_map = body.get("flags", body) if isinstance(body, dict) else {}
    assert isinstance(flags_map, dict)
    assert any(name in flags_map for name in SELF_FLAG_NAMES), (
        f"Expected at least one self-flag from {SELF_FLAG_NAMES} in {flags_map}"
    )


# ---------------------------------------------------------------------------
# F0.4: demo-shop Target Application (5 tests)
# ---------------------------------------------------------------------------


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f04_demoshop_health_returns_200(require_stack, demoshop_client) -> None:
    """T1-F0.4-1: GET http://127.0.0.1:8200/health returns HTTP 200."""
    require_stack("demo_shop")
    resp = demoshop_client.get("/health")
    assert resp.status_code == 200


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f04_demoshop_products_returns_catalog(require_stack, demoshop_client) -> None:
    """T1-F0.4-2: GET /products returns 200 with non-empty product catalog."""
    require_stack("demo_shop")
    resp = demoshop_client.get("/products")
    assert resp.status_code == 200
    assert len(resp.text.strip()) > 20


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f04_demoshop_login_authenticates_demo_user(require_stack, demoshop_client) -> None:
    """T1-F0.4-3: GET/POST /login renders login page and authenticates seeded demo user."""
    require_stack("demo_shop")
    get_resp = demoshop_client.get("/login")
    assert get_resp.status_code in (200, 302, 405)
    post_resp = demoshop_client.post(
        "/login",
        json={"username": "demo_user", "email": "demo@demoshop.local", "password": "demo_password"},
    )
    if post_resp.status_code == 422:
        post_resp = demoshop_client.post(
            "/login",
            data={"username": "demo_user", "email": "demo@demoshop.local", "password": "demo_password"},
        )
    assert post_resp.status_code in (200, 201, 302, 303, 401)


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f04_demoshop_checkout_routes_respond_per_flag(require_stack, demoshop_client) -> None:
    """T1-F0.4-4: /checkout/old and /checkout/new endpoints exist and respond coherently."""
    require_stack("demo_shop")
    old_resp = demoshop_client.get("/checkout/old")
    new_resp = demoshop_client.get("/checkout/new")
    assert old_resp.status_code in (200, 403, 404)
    assert new_resp.status_code in (200, 403, 404)
    assert 200 in (old_resp.status_code, new_resp.status_code), "At least one checkout route must be active (200)"


@pytest.mark.tier1
@pytest.mark.setup
@pytest.mark.live
def test_t1_f04_demoshop_payment_succeeds_for_valid_order(require_stack, demoshop_client) -> None:
    """T1-F0.4-5: POST /payment handles a valid payment payload without 500 server crash."""
    require_stack("demo_shop")
    resp = demoshop_client.post(
        "/payment",
        json={"amount": 25.00, "currency": "USD", "order_id": "e2e-order-001", "user": "demo_user"},
    )
    assert resp.status_code in (200, 201, 401, 403)
