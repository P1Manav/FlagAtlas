"""Opaque-box HTTP helper flows for Flagsmith Admin API and FlagAtlas Backend."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from helpers.contracts import extract_list


def get_organisations(flagsmith_client: httpx.Client, auth_header: dict[str, str]) -> list[dict[str, Any]]:
    resp = flagsmith_client.get("/api/v1/organisations/", headers=auth_header)
    resp.raise_for_status()
    return extract_list(resp.json(), "results")


def get_projects(flagsmith_client: httpx.Client, master_key: str) -> list[dict[str, Any]]:
    resp = flagsmith_client.get(
        "/api/v1/projects/",
        headers={"Authorization": f"Api-Key {master_key}"},
    )
    resp.raise_for_status()
    return extract_list(resp.json(), "results")


def get_environments(
    flagsmith_client: httpx.Client, master_key: str, project_id: int
) -> list[dict[str, Any]]:
    resp = flagsmith_client.get(
        "/api/v1/environments/",
        params={"project": project_id},
        headers={"Authorization": f"Api-Key {master_key}"},
    )
    resp.raise_for_status()
    return extract_list(resp.json(), "results")


def find_project_by_name(
    flagsmith_client: httpx.Client, master_key: str, *name_fragments: str
) -> dict[str, Any]:
    projects = get_projects(flagsmith_client, master_key)
    for proj in projects:
        pname = str(proj.get("name", "")).lower()
        if any(frag.lower() in pname for frag in name_fragments):
            return proj
    assert projects, "No projects found in Flagsmith"
    return projects[0]


def get_env_by_name(
    flagsmith_client: httpx.Client, master_key: str, project_id: int, env_name: str
) -> dict[str, Any]:
    envs = get_environments(flagsmith_client, master_key, project_id)
    for env in envs:
        if str(env.get("name", "")).lower() == env_name.lower():
            return env
    raise AssertionError(f"Environment '{env_name}' not found in project {project_id}: {[e.get('name') for e in envs]}")


def get_env_feature_states(
    flagsmith_client: httpx.Client, master_key: str, env_api_key: str
) -> list[dict[str, Any]]:
    headers = {"Authorization": f"Api-Key {master_key}"}
    items: list[dict[str, Any]] = []
    next_url: str | None = f"/api/v1/environments/{env_api_key}/featurestates/?page_size=100"
    for _ in range(50):
        if not next_url:
            break
        resp = flagsmith_client.get(next_url, headers=headers)
        resp.raise_for_status()
        payload = resp.json()
        if isinstance(payload, list):
            items.extend(payload)
            break
        items.extend(payload.get("results", []))
        nxt = payload.get("next")
        next_url = str(nxt) if nxt else None

    # Enrich integer `feature` IDs with `feature_name` when omitted by Flagsmith API
    if any(isinstance(st.get("feature"), int) and not st.get("feature_name") for st in items):
        id_to_name: dict[int, str] = {}
        for proj in get_projects(flagsmith_client, master_key):
            fr = flagsmith_client.get(
                f"/api/v1/projects/{proj['id']}/features/",
                params={"page_size": 200},
                headers=headers,
            )
            if fr.status_code == 200:
                for fobj in extract_list(fr.json(), "results"):
                    if "id" in fobj and "name" in fobj:
                        id_to_name[int(fobj["id"])] = str(fobj["name"])
        for st in items:
            feat = st.get("feature")
            if isinstance(feat, int) and not st.get("feature_name"):
                if feat in id_to_name:
                    st["feature_name"] = id_to_name[feat]
    return items


def find_feature_state(
    flagsmith_client: httpx.Client,
    master_key: str,
    env_api_key: str,
    predicate: Callable[[str, dict[str, Any]], bool],
) -> dict[str, Any]:
    states = get_env_feature_states(flagsmith_client, master_key, env_api_key)
    for st in states:
        feat = st.get("feature")
        fname = feat.get("name") if isinstance(feat, dict) else str(st.get("feature_name") or "")
        if predicate(fname, st):
            return st
    raise AssertionError(f"No matching feature state found in env {env_api_key}")


def get_backend_flags(backend_client: httpx.Client, auth_headers: dict[str, str]) -> list[dict[str, Any]]:
    resp = backend_client.get("/api/flags", headers=auth_headers)
    assert resp.status_code == 200, f"GET /api/flags failed: {resp.status_code} {resp.text}"
    return extract_list(resp.json(), "flags", "items", "results")


def find_backend_flag(
    backend_client: httpx.Client,
    auth_headers: dict[str, str],
    predicate: Callable[[dict[str, Any]], bool] | None = None,
) -> dict[str, Any]:
    flags = get_backend_flags(backend_client, auth_headers)
    assert flags, "GET /api/flags returned empty list"
    if predicate is None:
        return flags[0]
    for flag in flags:
        if predicate(flag):
            return flag
    return flags[0]


def pick_flag_id(flag_obj: dict[str, Any]) -> int:
    for key in ("id", "feature_id", "flag_id"):
        if key in flag_obj and flag_obj[key] is not None:
            return int(flag_obj[key])
    raise AssertionError(f"Flag object missing id field: {flag_obj}")
