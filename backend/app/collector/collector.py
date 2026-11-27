"""Collector Service: Polls Flagsmith Admin API, Diffs Snapshots, and Updates Ledger."""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any

from app.analyzers.leak_radar import sanitize_data
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.db.ledger import append_ledger_entry
from app.db.session import get_connection

admin_client = FlagsmithAdminClient()
_SYNC_LOCK = threading.Lock()


def sync_flagsmith_state(actor: str = "collector") -> dict[str, Any]:
    """Poll Flagsmith Admin API, diff against previous snapshots, record ledger changes, and detect deleted flags.

    Honest OSS Flagsmith limitation:
    Flagsmith Open Source Free edition enforces MAX_PROJECTS_IN_FREE_PLAN=1 (or single active project context).
    FlagAtlas targets the configured `settings.flagsmith_project_id` or falls back to the first available project.
    """
    with _SYNC_LOCK:
        return _sync_flagsmith_state_locked(actor=actor)


def _sync_flagsmith_state_locked(actor: str = "collector") -> dict[str, Any]:
    projects = admin_client.get_projects()
    if not projects:
        return {"status": "ok", "changes_detected": 0, "flags_synced": 0, "oss_limitation": "Single project scope enforced by Flagsmith OSS"}

    # Use configured project_id or discover demo project
    target_pid = getattr(settings, "flagsmith_project_id", 1)
    proj = next((p for p in projects if int(p.get("id", 0)) == target_pid), None)
    if not proj:
        proj = next((p for p in projects if "demo" in str(p.get("name", "")).lower()), projects[0])
    project_id = int(proj["id"])

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_envs = pool.submit(admin_client.get_environments, project_id)
        f_feats = pool.submit(admin_client.get_features, project_id)
        f_tags = pool.submit(admin_client.get_tags, project_id) if hasattr(admin_client, "get_tags") else None
        envs = f_envs.result()
        features = f_feats.result()
        raw_tag_defs = f_tags.result() if f_tags else []

        env_map = {e["api_key"]: e["name"] for e in envs if "api_key" in e and "name" in e}
        env_by_name = {e["name"].lower(): e["api_key"] for e in envs if "name" in e and "api_key" in e}

        tag_id_to_label = {
            int(t["id"]): str(t["label"])
            for t in raw_tag_defs
            if isinstance(t, dict) and "id" in t and "label" in t
        }
        current_feature_ids = {int(f["id"]) for f in features}

        # Fetch per-environment feature states concurrently
        env_states_by_env: dict[str, dict[int, dict[str, Any]]] = {}  # env_key -> {feature_id -> state}
        fs_futures = {
            env["api_key"]: pool.submit(admin_client.get_env_feature_states, env["api_key"], False)
            for env in envs
        }
        for key, fut in fs_futures.items():
            states = fut.result()
            state_map: dict[int, dict[str, Any]] = {}
            for st in states:
                feat_info = st.get("feature")
                fid = feat_info.get("id") if isinstance(feat_info, dict) else st.get("feature")
                if fid:
                    state_map[int(fid)] = st
            env_states_by_env[key] = state_map

    conn = get_connection()
    changes_detected = 0
    total_flags = len(features)
    now_ts = datetime.now(timezone.utc).isoformat()

    try:
        with conn:
            cur = conn.cursor()
            # Fetch existing snapshots
            cur.execute("SELECT * FROM flag_snapshots")
            existing_snapshots = {int(r["feature_id"]): dict(r) for r in cur.fetchall()}

            # 1. Detect removed / deleted flags
            for fid, prior in existing_snapshots.items():
                if fid not in current_feature_ids:
                    fname = prior["name"]
                    cur.execute("DELETE FROM flag_snapshots WHERE feature_id = ?", (fid,))
                    changes_detected += 1
                    prior_states = json.loads(prior["states"]) if prior["states"] else {}
                    append_ledger_entry(
                        event_type="FLAG_REMOVED",
                        actor=actor,
                        environment="all",
                        flag_name=fname,
                        details={
                            "feature_id": fid,
                            "name": fname,
                            "previous_states": prior_states,
                            "note": "Flag deleted in Flagsmith, snapshot pruned from inventory",
                        },
                        timestamp=now_ts,
                        existing_conn=conn,
                    )

            # 2. Add new or update existing flags
            for feat in features:
                fid = int(feat["id"])
                fname = feat["name"]
                desc = feat.get("description") or ""
                server_only = 1 if feat.get("is_server_key_only") else 0
                raw_owners = feat.get("owners") or []
                owners = [
                    (o.get("email") or str(o.get("id"))) if isinstance(o, dict) else str(o)
                    for o in raw_owners
                ]
                raw_tags = feat.get("tags") or []
                tags = [
                    tag_id_to_label.get(int(t), str(t))
                    if isinstance(t, int)
                    else (str(t.get("label")) if isinstance(t, dict) and "label" in t else str(t))
                    for t in raw_tags
                ]

                # Compile per-environment state map
                states_obj: dict[str, Any] = {}
                for env in envs:
                    e_name = env["name"]
                    e_key = env["api_key"]
                    fs = env_states_by_env.get(e_key, {}).get(fid)
                    if fs:
                        states_obj[e_name] = {
                            "id": fs["id"],
                            "enabled": bool(fs.get("enabled", False)),
                            "feature_state_value": fs.get("feature_state_value"),
                            "environment_key": e_key,
                            "version": fs.get("version", 1),
                            "multivariate_feature_state_values": fs.get("multivariate_feature_state_values") or [],
                            "multivariate_options": feat.get("multivariate_options") or [],
                        }

                # Sanitize data before persistence (never store raw secrets)
                clean_states = sanitize_data(states_obj)
                clean_desc = sanitize_data(desc)
                clean_owners = sanitize_data(owners)

                states_json = json.dumps(clean_states, sort_keys=True)
                owners_json = json.dumps(clean_owners, sort_keys=True)
                tags_json = json.dumps(tags, sort_keys=True)

                if fid not in existing_snapshots:
                    # New flag discovered
                    cur.execute(
                        """
                        INSERT INTO flag_snapshots (feature_id, name, project_id, description, is_server_key_only, owners, tags, states, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (fid, fname, project_id, clean_desc, server_only, owners_json, tags_json, states_json, now_ts),
                    )
                    changes_detected += 1
                    append_ledger_entry(
                        event_type="FLAG_DISCOVERED",
                        actor=actor,
                        environment=None,
                        flag_name=fname,
                        details={"feature_id": fid, "name": fname, "states": clean_states},
                        timestamp=now_ts,
                        existing_conn=conn,
                    )
                else:
                    prior = existing_snapshots[fid]
                    prior_states = json.loads(prior["states"]) if prior["states"] else {}
                    # Compare states, description, tags, and owners
                    if (
                        prior_states != clean_states
                        or prior["description"] != clean_desc
                        or prior["is_server_key_only"] != server_only
                        or prior.get("tags") != tags_json
                        or prior.get("owners") != owners_json
                    ):
                        cur.execute(
                            """
                            UPDATE flag_snapshots
                            SET description = ?, is_server_key_only = ?, owners = ?, tags = ?, states = ?, updated_at = ?
                            WHERE feature_id = ?
                            """,
                            (clean_desc, server_only, owners_json, tags_json, states_json, now_ts, fid),
                        )
                        changes_detected += 1
                        append_ledger_entry(
                            event_type="FLAG_UPDATED",
                            actor=actor,
                            environment="multiple",
                            flag_name=fname,
                            details={
                                "feature_id": fid,
                                "name": fname,
                                "previous_states": prior_states,
                                "new_states": clean_states,
                            },
                            timestamp=now_ts,
                            existing_conn=conn,
                        )
    finally:
        conn.close()

    return {
        "status": "ok",
        "project_id": project_id,
        "flags_synced": total_flags,
        "changes_detected": changes_detected,
        "oss_limitation": "Single project scope (OSS limitation)",
    }
