"""Flagsmith REST SDK client for DemoShop with AST-scannable flag helpers."""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=False)


class FlagClient:
    """Evaluates DemoShop flags via Flagsmith SDK API using client & server keys."""

    def __init__(self, cache_ttl_seconds: float = 1.0) -> None:
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[tuple[str, str | None], tuple[float, dict[str, dict[str, Any]]]] = {}
        # Optional test override: {(key_kind, user_id): {flag_name: {"enabled": bool, "feature_state_value": Any}}}
        self._override_flags: dict[str, dict[str, Any]] | None = None

    @property
    def base_url(self) -> str:
        return (os.environ.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")

    @property
    def client_key(self) -> str:
        return (
            os.environ.get("DEMO_SHOP_CLIENT_KEY")
            or os.environ.get("FLAGSMITH_PROD_ENV_KEY")
            or ""
        ).strip()

    @property
    def server_key(self) -> str:
        return (
            os.environ.get("DEMO_SHOP_SERVER_KEY")
            or os.environ.get("FLAGSMITH_PROD_SERVER_KEY")
            or ""
        ).strip()

    def clear_cache(self) -> None:
        self._cache.clear()

    def _fetch_flags_map(self, env_key: str, user_id: str | None = None) -> dict[str, dict[str, Any]]:
        if self._override_flags is not None:
            if env_key == self.client_key and env_key != self.server_key:
                return {
                    k: v
                    for k, v in self._override_flags.items()
                    if not v.get("is_server_key_only", False)
                }
            return dict(self._override_flags)

        if not env_key:
            return {}

        cache_key = (env_key, user_id)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and (now - cached[0]) < self.cache_ttl_seconds:
            return cached[1]

        headers = {"X-Environment-Key": env_key}
        try:
            with httpx.Client(base_url=self.base_url, timeout=2.0) as client:
                if user_id:
                    resp = client.get(
                        "/api/v1/identities/",
                        headers=headers,
                        params={"identifier": user_id},
                    )
                    if resp.status_code == 200:
                        raw_flags = resp.json().get("flags", [])
                    else:
                        raw_flags = []
                else:
                    resp = client.get("/api/v1/flags/", headers=headers)
                    raw_flags = resp.json() if resp.status_code == 200 else []
        except httpx.HTTPError:
            return cached[1] if cached else {}

        parsed: dict[str, dict[str, Any]] = {}
        for item in raw_flags:
            feat = item.get("feature") or {}
            name = feat.get("name")
            if name:
                parsed[name] = {
                    "enabled": bool(item.get("enabled", False)),
                    "feature_state_value": item.get("feature_state_value"),
                    "feature_id": feat.get("id"),
                    "type": feat.get("type"),
                }

        self._cache[cache_key] = (now, parsed)
        return parsed

    def get_server_flags(self, user_id: str | None = None) -> dict[str, dict[str, Any]]:
        key = self.server_key or self.client_key
        return self._fetch_flags_map(key, user_id=user_id)

    def get_client_flags(self, user_id: str | None = None) -> dict[str, dict[str, Any]]:
        return self._fetch_flags_map(self.client_key, user_id=user_id)

    def sync_identity_traits(self, identifier: str, traits: list[dict[str, Any]]) -> dict[str, Any] | None:
        key = self.client_key or self.server_key
        if not key or self._override_flags is not None:
            return None
        try:
            with httpx.Client(base_url=self.base_url, timeout=2.0) as client:
                resp = client.post(
                    "/api/v1/identities/",
                    headers={"X-Environment-Key": key},
                    json={"identifier": identifier, "traits": traits},
                )
                self.clear_cache()
                if resp.status_code == 200:
                    return resp.json()
        except httpx.HTTPError:
            return None
        return None


flag_client = FlagClient()


def is_feature_enabled(flag_name: str, user_id: str | None = None) -> bool:
    """Server-side flag check (can evaluate is_server_key_only flags)."""
    flags = flag_client.get_server_flags(user_id=user_id)
    entry = flags.get(flag_name)
    return bool(entry.get("enabled", False)) if entry else False


def get_feature_value(flag_name: str, user_id: str | None = None, default: Any = None) -> Any:
    """Server-side feature value lookup."""
    flags = flag_client.get_server_flags(user_id=user_id)
    entry = flags.get(flag_name)
    if not entry:
        return default
    val = entry.get("feature_state_value")
    return default if val is None else val


def is_client_feature_enabled(flag_name: str, user_id: str | None = None) -> bool:
    """Client-key flag check (automatically excludes is_server_key_only flags)."""
    flags = flag_client.get_client_flags(user_id=user_id)
    entry = flags.get(flag_name)
    return bool(entry.get("enabled", False)) if entry else False
