"""Official Flagsmith Python SDK client for DemoShop with AST-scannable flag helpers."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from flagsmith import Flagsmith

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env", override=False)

# Seeded synthetic identities & traits (matches scripts/seed.py; zero real PII)
DEMO_IDENTITIES: dict[str, dict[str, Any]] = {
    "user_alice_vip": {
        "label": "Alice (VIP + Beta)",
        "traits": {"tier": "vip", "age": 34, "income_bracket": "high", "country": "US", "beta_opt_in": "true"},
    },
    "user_bob_student": {
        "label": "Bob (Student, Age 20, Beta)",
        "traits": {"tier": "standard", "age": 20, "income_bracket": "low", "country": "US", "beta_opt_in": "true"},
    },
    "user_carol_patient": {
        "label": "Carol (Health Trait Demo)",
        "traits": {"tier": "standard", "age": 45, "income_bracket": "middle", "health_condition": "chronic_demo_only", "country": "CA"},
    },
    "user_dave_standard": {
        "label": "Dave (Standard Shopper)",
        "traits": {"tier": "standard", "age": 29, "income_bracket": "middle", "country": "GB", "beta_opt_in": "false"},
    },
    "user_eve_minor": {
        "label": "Eve (Minor, Age 17)",
        "traits": {"tier": "standard", "age": 17, "income_bracket": "low", "country": "US"},
    },
    "user_frank_admin": {
        "label": "Frank (Internal VIP)",
        "traits": {"tier": "vip", "age": 39, "income_bracket": "high", "country": "US", "beta_opt_in": "true"},
    },
    "user_grace_vip_health": {
        "label": "Grace (VIP + Health Trait)",
        "traits": {"tier": "vip", "age": 52, "income_bracket": "high", "health_condition": "mobility_demo_only", "country": "DE"},
    },
    "user_heidi_guest": {
        "label": "Heidi (Guest Tier)",
        "traits": {"tier": "guest", "age": 25, "income_bracket": "middle", "country": "AU"},
    },
}


class FlagClient:
    """Evaluates DemoShop flags via official Flagsmith Python SDK (remote client key & local/server key)."""

    def __init__(self, cache_ttl_seconds: float = 1.0) -> None:
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: dict[tuple[str, str | None], tuple[float, dict[str, dict[str, Any]]]] = {}
        # Optional test override: {flag_name: {"enabled": bool, "feature_state_value": Any}}
        self._override_flags: dict[str, dict[str, Any]] | None = None
        self._lock = threading.Lock()
        self._client_sdk: Flagsmith | None = None
        self._client_sdk_key: str = ""
        self._server_sdk: Flagsmith | None = None
        self._server_sdk_key: str = ""

    @property
    def base_url(self) -> str:
        return (os.environ.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")

    @property
    def ui_url(self) -> str:
        return (os.environ.get("FLAGSMITH_UI_URL") or "http://127.0.0.1:8080").rstrip("/")

    @property
    def project_id(self) -> str:
        return (os.environ.get("FLAGSMITH_PROJECT_ID") or "1").strip()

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

    def _get_client_sdk(self) -> Flagsmith | None:
        key = self.client_key
        if not key:
            return None
        with self._lock:
            if self._client_sdk is None or self._client_sdk_key != key:
                self._client_sdk = Flagsmith(
                    environment_key=key,
                    api_url=f"{self.base_url}/api/v1/",
                    request_timeout_seconds=2,
                )
                self._client_sdk_key = key
            return self._client_sdk

    def _get_server_sdk(self) -> Flagsmith | None:
        key = self.server_key
        if not key:
            return None
        with self._lock:
            if self._server_sdk is None or self._server_sdk_key != key:
                use_local = key.startswith("ser.")
                self._server_sdk = Flagsmith(
                    environment_key=key,
                    api_url=f"{self.base_url}/api/v1/",
                    enable_local_evaluation=use_local,
                    environment_refresh_interval_seconds=2,
                    request_timeout_seconds=2,
                )
                self._server_sdk_key = key
            return self._server_sdk

    def _identity_traits(self, user_id: str | None) -> dict[str, Any]:
        if not user_id:
            return {}
        entry = DEMO_IDENTITIES.get(user_id)
        return dict(entry["traits"]) if entry else {}

    def _parse_sdk_flags(self, flags_obj: Any, sdk_mode: str) -> dict[str, dict[str, Any]]:
        parsed: dict[str, dict[str, Any]] = {}
        raw_all = flags_obj.all_flags()
        iterable = raw_all.values() if isinstance(raw_all, dict) else raw_all
        for flag in iterable:
            name = getattr(flag, "feature_name", None) or getattr(flag, "name", None)
            if not name and isinstance(getattr(flag, "feature", None), dict):
                name = flag.feature.get("name")
            if not name:
                continue
            reason = getattr(flag, "reason", None) or ("Environment Default" if getattr(flag, "is_default", True) else "Targeting Match")
            parsed[str(name)] = {
                "enabled": bool(flag.enabled),
                "feature_state_value": flag.value,
                "feature_id": getattr(flag, "feature_id", None),
                "reason": str(reason),
                "is_default": bool(getattr(flag, "is_default", False)),
                "sdk_mode": sdk_mode,
            }
        return parsed

    def _fetch_flags_map(self, env_key: str, user_id: str | None = None, is_server: bool = False) -> dict[str, dict[str, Any]]:
        if self._override_flags is not None:
            if not is_server and env_key == self.client_key and env_key != self.server_key:
                return {
                    k: {
                        **v,
                        "reason": "Test Override (Client Key)",
                        "sdk_mode": "Remote SDK (Client Key)",
                    }
                    for k, v in self._override_flags.items()
                    if not v.get("is_server_key_only", False)
                }
            return {
                k: {
                    **v,
                    "reason": "Test Override (Server Key)" if is_server else "Test Override",
                    "sdk_mode": "Local Eval SDK (Server Key)" if is_server else "Remote SDK (Client Key)",
                }
                for k, v in self._override_flags.items()
            }

        if not env_key:
            return {}

        cache_key = (env_key, user_id)
        now = time.monotonic()
        cached = self._cache.get(cache_key)
        if cached and (now - cached[0]) < self.cache_ttl_seconds:
            return cached[1]

        sdk = self._get_server_sdk() if is_server else self._get_client_sdk()
        sdk_mode = (
            "Local Eval SDK (Server Key)"
            if (is_server and env_key.startswith("ser."))
            else "Remote SDK (Client Key)"
        )
        if sdk is None:
            return {}

        try:
            if user_id:
                traits = self._identity_traits(user_id)
                flags_obj = sdk.get_identity_flags(identifier=user_id, traits=traits or None)
            else:
                flags_obj = sdk.get_environment_flags()
            parsed = self._parse_sdk_flags(flags_obj, sdk_mode=sdk_mode)
        except Exception:
            return cached[1] if cached else {}

        self._cache[cache_key] = (now, parsed)
        return parsed

    def get_server_flags(self, user_id: str | None = None) -> dict[str, dict[str, Any]]:
        if self.server_key:
            return self._fetch_flags_map(self.server_key, user_id=user_id, is_server=True)
        return self._fetch_flags_map(self.client_key, user_id=user_id, is_server=False)

    def get_client_flags(self, user_id: str | None = None) -> dict[str, dict[str, Any]]:
        return self._fetch_flags_map(self.client_key, user_id=user_id, is_server=False)

    def get_inspector_snapshot(self, user_id: str | None = None) -> dict[str, Any]:
        """Return full Flagsmith Inspector payload combining client & server evaluations."""
        client_flags = self.get_client_flags(user_id=user_id)
        server_flags = self.get_server_flags(user_id=user_id)
        all_names = sorted(set(client_flags.keys()) | set(server_flags.keys()))
        items: list[dict[str, Any]] = []
        base_deep = f"{self.ui_url}/project/{self.project_id}/environment/{self.client_key or 'env'}/features"

        for fname in all_names:
            c_entry = client_flags.get(fname)
            s_entry = server_flags.get(fname)
            entry = c_entry or s_entry or {}
            server_only = fname not in client_flags and fname in server_flags
            sdk_mode = "Local Eval SDK (Server Key)" if server_only else (c_entry or s_entry or {}).get("sdk_mode", "Remote SDK (Client Key)")
            raw_val = entry.get("feature_state_value")
            reason = entry.get("reason") or "Environment Default"
            if server_only and "segment" not in reason.lower():
                reason = f"Server-Key Only • {reason}"
            call_fn = "is_feature_enabled" if server_only else "is_client_feature_enabled"
            id_part = f'identifier="{user_id}"' if user_id else "get_environment_flags()"
            snippet = (
                f'flagsmith.get_identity_flags({id_part}).is_feature_enabled("{fname}")'
                if user_id
                else f'flagsmith.get_environment_flags().is_feature_enabled("{fname}")'
            )
            items.append({
                "name": fname,
                "enabled": bool(entry.get("enabled", False)),
                "value": raw_val,
                "reason": reason,
                "sdk_mode": sdk_mode,
                "is_server_key_only": server_only,
                "helper": call_fn,
                "code_snippet": snippet,
                "deep_link": f"{base_deep}?search={fname}",
            })

        return {
            "identity": {
                "identifier": user_id or "anonymous",
                "traits": self._identity_traits(user_id),
            },
            "flags": items,
            "evaluated_at": datetime.now(timezone.utc).isoformat(),
            "flagsmith_ui_url": self.ui_url,
            "client_sdk_mode": "Remote Evaluation (Client Key)" if self.client_key else "Offline/Test",
            "server_sdk_mode": "Local Evaluation (Server Key, 2s refresh)" if self.server_key.startswith("ser.") else "Remote Evaluation",
        }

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
    """Server-side flag check via Flagsmith SDK (can evaluate is_server_key_only flags)."""
    flags = flag_client.get_server_flags(user_id=user_id)
    entry = flags.get(flag_name)
    return bool(entry.get("enabled", False)) if entry else False


def get_feature_value(flag_name: str, user_id: str | None = None, default: Any = None) -> Any:
    """Server-side feature value lookup via Flagsmith SDK."""
    flags = flag_client.get_server_flags(user_id=user_id)
    entry = flags.get(flag_name)
    if not entry:
        return default
    val = entry.get("feature_state_value")
    return default if val is None else val


def is_client_feature_enabled(flag_name: str, user_id: str | None = None) -> bool:
    """Client-key flag check via Flagsmith SDK (automatically excludes is_server_key_only flags)."""
    flags = flag_client.get_client_flags(user_id=user_id)
    entry = flags.get(flag_name)
    return bool(entry.get("enabled", False)) if entry else False
