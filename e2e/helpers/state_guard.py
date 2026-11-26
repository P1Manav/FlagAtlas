"""Non-destructive Flagsmith state snapshot and guaranteed teardown restore."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx

from helpers.allowlist import validate_localhost_url


@dataclass
class FlagStateSnapshot:
    """Recorded live Flagsmith feature state before an E2E mutation."""

    environment_api_key: str
    feature_state_id: int
    feature_id: int
    feature_name: str
    enabled: bool
    feature_state_value: Any


class FlagStateGuard:
    """Snapshots Flagsmith feature states and restores them unconditionally on teardown."""

    def __init__(
        self,
        flagsmith_url: str,
        master_api_key: str,
        backend_url: str | None = None,
        backend_headers: dict[str, str] | None = None,
    ) -> None:
        self.flagsmith_url = validate_localhost_url(flagsmith_url, label="flagsmith_url").rstrip("/")
        self.master_api_key = master_api_key
        self.backend_url = (
            validate_localhost_url(backend_url, label="backend_url").rstrip("/")
            if backend_url
            else None
        )
        self.backend_headers = backend_headers or {}
        self._snapshots: dict[tuple[str, int], FlagStateSnapshot] = {}

    def _fs_headers(self) -> dict[str, str]:
        return {"Authorization": f"Api-Key {self.master_api_key}"}

    def snapshot_feature(self, env_api_key: str, feature_name: str) -> FlagStateSnapshot:
        """Fetch and store the current live Flagsmith state for `feature_name` in `env_api_key`."""
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                f"{self.flagsmith_url}/api/v1/environments/{env_api_key}/featurestates/",
                headers=self._fs_headers(),
            )
            resp.raise_for_status()
            payload = resp.json()

        results = payload.get("results", payload) if isinstance(payload, dict) else payload
        for item in results:
            feat = item.get("feature")
            name = feat.get("name") if isinstance(feat, dict) else item.get("feature_name")
            feat_id = feat.get("id") if isinstance(feat, dict) else feat
            if name == feature_name:
                snap = FlagStateSnapshot(
                    environment_api_key=env_api_key,
                    feature_state_id=int(item["id"]),
                    feature_id=int(feat_id),
                    feature_name=feature_name,
                    enabled=bool(item["enabled"]),
                    feature_state_value=item.get("feature_state_value"),
                )
                self._snapshots.setdefault((env_api_key, snap.feature_state_id), snap)
                return snap
        raise LookupError(f"Feature '{feature_name}' not found in environment '{env_api_key}'")

    def snapshot_by_id(self, env_api_key: str, feature_state_id: int) -> FlagStateSnapshot:
        """Fetch and store current live state for a specific `feature_state_id`."""
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(
                f"{self.flagsmith_url}/api/v1/environments/{env_api_key}/featurestates/{feature_state_id}/",
                headers=self._fs_headers(),
            )
            resp.raise_for_status()
            item = resp.json()

        feat = item.get("feature")
        feat_id = feat.get("id") if isinstance(feat, dict) else int(feat or 0)
        name = feat.get("name") if isinstance(feat, dict) else str(item.get("feature_name") or feat_id)
        snap = FlagStateSnapshot(
            environment_api_key=env_api_key,
            feature_state_id=int(item["id"]),
            feature_id=feat_id,
            feature_name=name,
            enabled=bool(item["enabled"]),
            feature_state_value=item.get("feature_state_value"),
        )
        self._snapshots.setdefault((env_api_key, snap.feature_state_id), snap)
        return snap

    def restore_all(self) -> list[str]:
        """Restore any modified snapshots back to their pre-test Flagsmith state."""
        restored: list[str] = []
        if not self._snapshots or not self.master_api_key:
            return restored

        with httpx.Client(timeout=10.0) as client:
            for (env_key, fs_id), snap in reversed(list(self._snapshots.items())):
                url = f"{self.flagsmith_url}/api/v1/environments/{env_key}/featurestates/{fs_id}/"
                curr = client.get(url, headers=self._fs_headers())
                if curr.status_code != 200:
                    continue
                live = curr.json()
                if (
                    bool(live.get("enabled")) != snap.enabled
                    or live.get("feature_state_value") != snap.feature_state_value
                ):
                    patch_resp = client.patch(
                        url,
                        headers=self._fs_headers(),
                        json={
                            "enabled": snap.enabled,
                            "feature_state_value": snap.feature_state_value,
                        },
                    )
                    patch_resp.raise_for_status()
                    restored.append(f"{snap.feature_name}@{env_key}")

            if restored and self.backend_url and self.backend_headers:
                try:
                    client.post(
                        f"{self.backend_url}/api/collector/sync",
                        headers=self.backend_headers,
                    )
                except httpx.HTTPError:
                    pass
        return restored
