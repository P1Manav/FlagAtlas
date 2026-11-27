"""Flagsmith Admin API Client for Collector and Action Service."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import settings, validate_target_url


class FlagsmithAdminClient:
    """Opaque-box client for self-hosted Flagsmith Admin API."""

    _feature_name_cache: dict[int, str] = {}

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

    def _get_paginated(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        auth_type: str = "api_key",
    ) -> list[dict[str, Any]]:
        """Fetch all pages of a Flagsmith DRF paginated endpoint by following `next` links."""
        results: list[dict[str, Any]] = []
        headers = self._headers(auth_type=auth_type)
        next_target: str | None = path
        current_params = dict(params or {})
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            for _ in range(50):  # Safety guard against cyclic pagination
                if not next_target:
                    break
                if next_target.startswith("http://") or next_target.startswith("https://"):
                    # Keep path+query relative to base_url or use direct URL
                    resp = client.get(next_target, headers=headers)
                else:
                    resp = client.get(next_target, params=current_params, headers=headers)
                current_params = {}  # Query string is already encoded in `next`
                if resp.status_code != 200:
                    break
                data = resp.json()
                if isinstance(data, list):
                    results.extend(data)
                    break
                if isinstance(data, dict):
                    page_items = data.get("results")
                    if isinstance(page_items, list):
                        results.extend(page_items)
                    nxt = data.get("next")
                    next_target = str(nxt) if nxt else None
                else:
                    break
        return results

    def get_organisations(self) -> list[dict[str, Any]]:
        return self._get_paginated("/api/v1/organisations/", auth_type="token")

    def get_organisation_users(self, org_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/organisations/{org_id}/users/", auth_type="token")

    def get_organisation_groups(self, org_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/organisations/{org_id}/groups/", auth_type="token")

    def get_master_api_keys(self, org_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/organisations/{org_id}/master-api-keys/", auth_type="token")

    def get_projects(self, org_id: int | None = None, auth_type: str = "api_key") -> list[dict[str, Any]]:
        params = {"organisation": org_id} if org_id else {}
        return self._get_paginated("/api/v1/projects/", params=params, auth_type=auth_type)

    def get_environments(self, project_id: int, auth_type: str = "api_key") -> list[dict[str, Any]]:
        return self._get_paginated("/api/v1/environments/", params={"project": project_id}, auth_type=auth_type)

    def get_tags(self, project_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/projects/{project_id}/tags/", params={"page_size": 200})

    def get_features(self, project_id: int, env_id: int | None = None, auth_type: str = "api_key") -> list[dict[str, Any]]:
        params: dict[str, Any] = {"page_size": 100}
        if env_id:
            params["environment"] = env_id
        return self._get_paginated(f"/api/v1/projects/{project_id}/features/", params=params, auth_type=auth_type)

    def get_env_feature_states(self, env_api_key: str, resolve_names: bool = True) -> list[dict[str, Any]]:
        items = self._get_paginated(
            f"/api/v1/environments/{env_api_key}/featurestates/",
            params={"page_size": 100},
        )
        if resolve_names:
            missing_ids = {
                int(st["feature"])
                for st in items
                if isinstance(st.get("feature"), int)
                and not st.get("feature_name")
                and int(st["feature"]) not in self._feature_name_cache
            }
            if missing_ids:
                for proj in self.get_projects():
                    for fobj in self.get_features(int(proj["id"])):
                        if "id" in fobj and "name" in fobj:
                            self._feature_name_cache[int(fobj["id"])] = str(fobj["name"])
            for st in items:
                feat = st.get("feature")
                if isinstance(feat, int) and not st.get("feature_name") and feat in self._feature_name_cache:
                    st["feature_name"] = self._feature_name_cache[feat]
        return items

    def get_feature_dependencies(self, env_api_key: str, feature_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/environments/{env_api_key}/features/{feature_id}/dependencies/")

    def get_segments(self, project_id: int) -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/projects/{project_id}/segments/", params={"page_size": 100})

    def get_identities(self, env_api_key: str, auth_type: str = "token") -> list[dict[str, Any]]:
        return self._get_paginated(f"/api/v1/environments/{env_api_key}/identities/", auth_type=auth_type)

    def get_feature_state(self, env_api_key: str, feature_state_id: int) -> dict[str, Any]:
        with httpx.Client(base_url=self.base_url, timeout=10.0) as client:
            resp = client.get(
                f"/api/v1/environments/{env_api_key}/featurestates/{feature_state_id}/",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()
