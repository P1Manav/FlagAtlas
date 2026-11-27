"""Shared pytest fixtures, localhost allowlist enforcement, and progressive gating."""

from __future__ import annotations

import importlib.util
import os
import sys
from collections.abc import Generator
from typing import Any

# Enforce zero bytecode emission in workspace (never write __pycache__ into flagsmith/)
sys.dont_write_bytecode = True

import httpx
import pytest

from helpers.allowlist import validate_localhost_url
from helpers.contracts import E2EConfig, extract_token, load_e2e_config
from helpers.ports import is_port_listening, require_services, should_fail_on_missing_live
from helpers.state_guard import FlagStateGuard


def pytest_configure(config: pytest.Config) -> None:
    """Validate localhost target allowlist on pytest session startup."""
    cfg = load_e2e_config()
    for name, url in cfg.service_urls.items():
        validate_localhost_url(url, label=name)


@pytest.fixture(scope="session")
def e2e_config() -> E2EConfig:
    """Validated E2E configuration loaded read-only from env / `.env`."""
    return load_e2e_config()


@pytest.fixture(scope="session")
def flagsmith_client(e2e_config: E2EConfig) -> Generator[httpx.Client, None, None]:
    """Opaque-box HTTP client pointing at localhost Flagsmith API."""
    validate_localhost_url(e2e_config.flagsmith_url, label="flagsmith_url")
    with httpx.Client(base_url=e2e_config.flagsmith_url, timeout=15.0) as client:
        yield client


@pytest.fixture(scope="session")
def backend_client(e2e_config: E2EConfig) -> Generator[httpx.Client, None, None]:
    """Opaque-box HTTP client pointing at localhost FlagAtlas Backend."""
    validate_localhost_url(e2e_config.backend_url, label="backend_url")
    with httpx.Client(base_url=e2e_config.backend_url, timeout=15.0) as client:
        yield client


@pytest.fixture(scope="session")
def demoshop_client(e2e_config: E2EConfig) -> Generator[httpx.Client, None, None]:
    """Opaque-box HTTP client pointing at localhost demo-shop."""
    validate_localhost_url(e2e_config.demoshop_url, label="demoshop_url")
    with httpx.Client(base_url=e2e_config.demoshop_url, timeout=15.0) as client:
        yield client


@pytest.fixture(scope="session")
def flagsmith_user_token(
    e2e_config: E2EConfig, flagsmith_client: httpx.Client
) -> str:
    """Acquire Flagsmith user Token via `/api/v1/auth/login/` or configured token."""
    require_services(["flagsmith_api"], priority_tiers=("setup", "p0"), service_urls=e2e_config.service_urls)
    if e2e_config.flagsmith_user_token:
        return e2e_config.flagsmith_user_token
    resp = flagsmith_client.post(
        "/api/v1/auth/login/",
        json={
            "email": e2e_config.flagsmith_admin_email,
            "password": e2e_config.flagsmith_admin_password,
        },
    )
    assert resp.status_code == 200, f"Flagsmith login failed: {resp.status_code} {resp.text}"
    token = extract_token(resp.json())
    assert token, f"No token key returned from Flagsmith login: {resp.text}"
    return token


@pytest.fixture(scope="session")
def flagsmith_master_key(
    e2e_config: E2EConfig, flagsmith_client: httpx.Client, flagsmith_user_token: str
) -> str:
    """Resolve Flagsmith Master API Key from env or Flagsmith Token session."""
    if e2e_config.flagsmith_master_api_key:
        return e2e_config.flagsmith_master_api_key
    orgs_resp = flagsmith_client.get(
        "/api/v1/organisations/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
    )
    assert orgs_resp.status_code == 200
    orgs = orgs_resp.json().get("results", orgs_resp.json())
    assert orgs, "No Flagsmith organisations found"
    org_id = orgs[0]["id"]
    keys_resp = flagsmith_client.get(
        f"/api/v1/organisations/{org_id}/master-api-keys/",
        headers={"Authorization": f"Token {flagsmith_user_token}"},
    )
    assert keys_resp.status_code == 200
    keys = keys_resp.json().get("results", keys_resp.json())
    if not keys:
        pytest.fail("FLAGSMITH_MASTER_API_KEY not set and no active Master API keys exist")
    prefix = keys[0].get("key") or keys[0].get("prefix")
    if not prefix:
        pytest.fail("FLAGSMITH_MASTER_API_KEY must be set in .env for Admin API calls")
    return str(prefix)


@pytest.fixture(scope="session")
def backend_auth_headers(e2e_config: E2EConfig) -> dict[str, str]:
    """Authenticate against FlagAtlas Backend (`POST /api/auth/login`) using an isolated client so `backend_client` stays unauthenticated."""
    require_services(["flagatlas_backend"], priority_tiers=("p0",), service_urls=e2e_config.service_urls)
    validate_localhost_url(e2e_config.backend_url, label="backend_url")
    last_status = 0
    last_text = ""
    with httpx.Client(base_url=e2e_config.backend_url, timeout=15.0) as login_client:
        for login_path in ("/api/auth/login", "/api/auth/login/"):
            resp = login_client.post(
                login_path,
                json={
                    "username": e2e_config.flagatlas_username,
                    "email": e2e_config.flagatlas_username,
                    "password": e2e_config.flagatlas_password,
                },
            )
            last_status = resp.status_code
            last_text = resp.text
            if resp.status_code in (200, 201):
                token = extract_token(resp.json())
                if token:
                    return {"Authorization": f"Bearer {token}"}
                if resp.cookies:
                    cookie_header = "; ".join(f"{k}={v}" for k, v in resp.cookies.items())
                    return {"Cookie": cookie_header}
    pytest.fail(
        f"FlagAtlas Backend login failed at {e2e_config.backend_url}/api/auth/login "
        f"(last status={last_status}: {last_text})"
    )


@pytest.fixture
def restore_flag_state(
    e2e_config: E2EConfig, flagsmith_master_key: str
) -> Generator[FlagStateGuard, None, None]:
    """Snapshot Flagsmith flag states before mutation and restore them in teardown."""
    backend_headers: dict[str, str] | None = None
    backend_url: str | None = None
    if is_port_listening("127.0.0.1", 8100):
        backend_url = e2e_config.backend_url
        with httpx.Client(base_url=backend_url, timeout=5.0) as client:
            resp = client.post(
                "/api/auth/login",
                json={
                    "username": e2e_config.flagatlas_username,
                    "email": e2e_config.flagatlas_username,
                    "password": e2e_config.flagatlas_password,
                },
            )
            if resp.status_code == 200:
                tok = extract_token(resp.json())
                if tok:
                    backend_headers = {"Authorization": f"Bearer {tok}"}

    guard = FlagStateGuard(
        flagsmith_url=e2e_config.flagsmith_url,
        master_api_key=flagsmith_master_key,
        backend_url=backend_url,
        backend_headers=backend_headers,
    )
    try:
        yield guard
    finally:
        guard.restore_all()


@pytest.fixture
def require_stack(request: pytest.FixtureRequest, e2e_config: E2EConfig) -> Any:
    """Return a helper callable that enforces progressive service readiness for the test's markers."""
    marker_tiers = tuple(
        m for m in ("setup", "p0", "p1", "p2") if request.node.get_closest_marker(m) is not None
    )

    def _require(*services: str) -> None:
        require_services(services, priority_tiers=marker_tiers, service_urls=e2e_config.service_urls)

    return _require


@pytest.fixture
def ui_page(request: pytest.FixtureRequest, e2e_config: E2EConfig) -> Generator[Any, None, None]:
    """Optional Playwright Chromium page fixture for `@pytest.mark.ui` tests.

    Skips cleanly if `playwright` Python package is absent unless `E2E_REQUIRE_UI=1`.
    """
    require_ui = os.environ.get("E2E_REQUIRE_UI", "").strip().lower() in {"1", "true", "yes"}
    if importlib.util.find_spec("playwright") is None:
        msg = "playwright Python package not installed (set E2E_REQUIRE_UI=1 to fail)"
        if require_ui:
            pytest.fail(msg)
        pytest.skip(msg)

    marker_tiers = tuple(
        m for m in ("setup", "p0", "p1", "p2") if request.node.get_closest_marker(m) is not None
    )
    require_services(
        ["flagatlas_frontend", "flagatlas_backend"],
        priority_tiers=marker_tiers,
        service_urls=e2e_config.service_urls,
    )

    from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Exception as exc:  # pragma: no cover - depends on local browser install
            if require_ui or should_fail_on_missing_live(marker_tiers):
                pytest.fail(f"Failed to launch Playwright Chromium: {exc}")
            pytest.skip(f"Playwright Chromium unavailable: {exc}")
        context = browser.new_context()
        page = context.new_page()
        try:
            yield page
        finally:
            context.close()
            browser.close()
