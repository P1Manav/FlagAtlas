"""Flagsmith Admin API Client for Collector and Action Service."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings, validate_target_url


class FlagsmithAdminClient:
    """Opaque-box client for self-hosted Flagsmith Admin API."""

    def __init__(self) -> None:
        self.base_url = validate_target_url(settings.flagsmith_url, label="flagsmith_url")

    def _headers(self, auth_type: str = "api_key") -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if auth_type == "token" and settings.flagsmith_user_token:
            headers["Authorization"] = f"Token {settings.flagsmith_user_token}"
        elif settings.flagsmith_master_api_key:
            headers["Authorization"] = f"Api-Key {settings.flagsmith_master_api_key}"
        elif settings.flagsmith_user_token:
            headers["Authorization"] = f"Token {settings.flagsmith_user_token}"
        return headers

    def get_organisations(self) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get("/api/v1/organisations/", headers=self._headers(auth_type="token"))
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_organisation_users(self, org_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(f"/api/v1/organisations/{org_id}/users/", headers=self._headers(auth_type="token"))
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_organisation_groups(self, org_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(f"/api/v1/organisations/{org_id}/groups/", headers=self._headers(auth_type="token"))
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_master_api_keys(self, org_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(f"/api/v1/organisations/{org_id}/master-api-keys/", headers=self._headers(auth_type="token"))
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_projects(self, org_id: int | None = None) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            params = {"organisation": org_id} if org_id else {}
            resp = client.get("/api/v1/projects/", params=params, headers=self._headers())
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_environments(self, project_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                "/api/v1/environments/",
                params={"project": project_id},
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_features(self, project_id: int, env_id: int | None = None) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            params: dict[str, Any] = {"page_size": 999}
            if env_id:
                params["environment"] = env_id
            resp = client.get(
                f"/api/v1/projects/{project_id}/features/",
                params=params,
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_env_feature_states(self, env_api_key: str) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/environments/{env_api_key}/featurestates/",
                params={"page_size": 999},
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_feature_dependencies(self, env_api_key: str, feature_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/environments/{env_api_key}/features/{feature_id}/dependencies/",
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_segments(self, project_id: int) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/projects/{project_id}/segments/",
                params={"page_size": 100},
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def get_identities(self, env_api_key: str) -> list[dict[str, Any]]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/environments/{env_api_key}/identities/",
                headers=self._headers(),
            )
            if resp.status_code != 200:
                return []
            data = resp.json()
            return data.get("results", data) if isinstance(data, dict) else data

    def patch_feature_state(
        self,
        env_api_key: str,
        feature_state_id: int,
        enabled: bool,
        feature_state_value: Any = None,
    ) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            payload: dict[str, Any] = {"enabled": enabled}
            if feature_state_value is not None:
                payload["feature_state_value"] = feature_state_value
            resp = client.patch(
                f"/api/v1/environments/{env_api_key}/featurestates/{feature_state_id}/",
                json=payload,
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()

    def get_feature_state(self, env_api_key: str, feature_state_id: int) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/environments/{env_api_key}/featurestates/{feature_state_id}/",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()
