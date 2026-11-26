"""Localhost service readiness probes and progressive execution gating."""

from __future__ import annotations

import os
import socket
from collections.abc import Iterable
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from helpers.allowlist import validate_localhost_url

DEFAULT_SERVICE_URLS: dict[str, str] = {
    "flagsmith_api": "http://127.0.0.1:8000",
    "flagsmith_ui": "http://127.0.0.1:8080",
    "flagatlas_backend": "http://127.0.0.1:8100",
    "demo_shop": "http://127.0.0.1:8200",
    "flagatlas_frontend": "http://127.0.0.1:5173",
}

DEFAULT_TCP_PORTS: dict[str, tuple[str, int]] = {
    "flagsmith_db": ("127.0.0.1", 5432),
    "flagsmith_api": ("127.0.0.1", 8000),
    "flagsmith_ui": ("127.0.0.1", 8080),
    "flagatlas_backend": ("127.0.0.1", 8100),
    "demo_shop": ("127.0.0.1", 8200),
    "flagatlas_frontend": ("127.0.0.1", 5173),
}

MILESTONE_SERVICES: dict[str, tuple[str, ...]] = {
    "setup": ("flagsmith_api", "flagsmith_ui", "demo_shop"),
    "p0": ("flagsmith_api", "flagatlas_backend", "demo_shop", "flagatlas_frontend"),
    "p1": ("flagsmith_api", "flagatlas_backend", "demo_shop", "flagatlas_frontend"),
    "p2": ("flagsmith_api", "flagatlas_backend", "demo_shop", "flagatlas_frontend"),
}


def resolve_host_port(service_name: str, service_urls: dict[str, str] | None = None) -> tuple[str, int]:
    """Resolve (host, port) for a named FlagAtlas stack service, validating localhost."""
    urls = service_urls or DEFAULT_SERVICE_URLS
    if service_name in urls:
        url = validate_localhost_url(urls[service_name], label=service_name)
        parsed = urlsplit(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        return host, port
    if service_name in DEFAULT_TCP_PORTS:
        return DEFAULT_TCP_PORTS[service_name]
    raise KeyError(f"Unknown service name: {service_name}")


def is_port_listening(host: str, port: int, timeout: float = 0.15) -> bool:
    """Return True if a localhost TCP port is accepting connections."""
    target_host = f"[{host}]" if ":" in host else host
    validate_localhost_url(f"http://{target_host}:{port}", label="probe_target")
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _truthy(val: str | None) -> bool:
    return (val or "").strip().lower() in {"1", "true", "yes", "on"}


def should_fail_on_missing_live(priority_tiers: Iterable[str] = ()) -> bool:
    """Determine whether missing live services/artifacts must fail hard instead of skipping."""
    if _truthy(os.environ.get("E2E_REQUIRE_LIVE")):
        return True
    raw_tiers = os.environ.get("E2E_REQUIRE_LIVE_TIERS", "")
    required = {t.strip().lower() for t in raw_tiers.split(",") if t.strip()}
    if not required:
        return False
    return bool(required.intersection({t.strip().lower() for t in priority_tiers}))


def require_services(
    services: Iterable[str],
    *,
    priority_tiers: Iterable[str] = (),
    service_urls: dict[str, str] | None = None,
) -> None:
    """Gate a live test: skip cleanly when unstarted unless E2E_REQUIRE_LIVE applies."""
    for svc in services:
        host, port = resolve_host_port(svc, service_urls=service_urls)
        if not is_port_listening(host, port):
            msg = f"{svc} not listening at {host}:{port} (set E2E_REQUIRE_LIVE=1 to fail)"
            if should_fail_on_missing_live(priority_tiers):
                pytest.fail(msg)
            pytest.skip(msg)


def require_workspace_artifact(
    path: Path,
    *,
    description: str,
    priority_tiers: Iterable[str] = (),
) -> Path:
    """Gate a file-based milestone artifact check cleanly during progressive delivery."""
    if not path.exists():
        msg = f"{description} missing at {path} (milestone pending; set E2E_REQUIRE_LIVE=1 to fail)"
        if should_fail_on_missing_live(priority_tiers):
            pytest.fail(msg)
        pytest.skip(msg)
    return path
