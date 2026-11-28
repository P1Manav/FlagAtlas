"""YAML Policy Engine with Live Action Service Auto-Revert and Violation Persistence."""

from __future__ import annotations

import fnmatch
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from app.actions.service import apply_action, approve_action, preview_action
from app.analyzers.leak_radar import check_denylist, scan_for_leaks
from app.config import WORKSPACE_ROOT, settings
from app.db.ledger import append_ledger_entry
from app.db.session import get_connection

POLICY_FILE = WORKSPACE_ROOT / "policies" / "default.yaml"

DISCLOSURE_TEXT = (
    "Direct changes made inside Flagsmith are detected by FlagAtlas (via polling and webhooks) "
    "and evaluated/reverted afterwards; FlagAtlas does not intercept or prevent direct edits inside Flagsmith itself. "
    "All FlagAtlas-initiated writes flow exclusively through the Action Service."
)


def load_policy_config() -> dict[str, Any]:
    if not POLICY_FILE.exists():
        return {"version": "1.0", "disclosure": DISCLOSURE_TEXT, "rules": []}
    return yaml.safe_load(POLICY_FILE.read_text(encoding="utf-8")) or {}


def record_revert_attempt(rule_id: str, flag_name: str, environment: str) -> None:
    now = time.time()
    conn = get_connection()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO policy_revert_history (rule_id, flag_name, environment, timestamp)
                VALUES (?, ?, ?, ?)
                """,
                (rule_id, flag_name, environment, now),
            )
    finally:
        conn.close()


def can_auto_revert(
    rule_id: str,
    flag_name: str,
    environment: str,
    max_reverts: int = 2,
    window_seconds: float = 600.0,
) -> bool:
    """Loop guard: returns False if too many reverts occurred within window."""
    cutoff = time.time() - window_seconds
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COUNT(*) AS cnt FROM policy_revert_history
            WHERE rule_id = ? AND flag_name = ? AND environment = ? AND timestamp >= ?
            """,
            (rule_id, flag_name, environment, cutoff),
        )
        row = cur.fetchone()
        count = int(row["cnt"]) if row else 0
        return count < max_reverts
    finally:
        conn.close()


def persist_violations(active_violations: list[dict[str, Any]]) -> None:
    """Persist current policy violations to policy_violations table with first_seen/last_seen history."""
    now_ts = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    try:
        with conn:
            cur = conn.cursor()
            cur.execute("SELECT id, status, first_seen FROM policy_violations")
            existing = {r["id"]: (r["status"], r["first_seen"]) for r in cur.fetchall()}

            active_ids = set()
            for v in active_violations:
                v_id = f"{v['rule_id']}:{v['flag_name']}:{v['environment']}"
                v["violation_id"] = v_id
                active_ids.add(v_id)
                status = "resolved" if v.get("auto_reverted") else "open"
                remed = json.dumps(v.get("remediation") or {})

                if v_id in existing:
                    v.setdefault("first_seen", existing[v_id][1] or now_ts)
                    v.setdefault("last_seen", now_ts)
                    cur.execute(
                        """
                        UPDATE policy_violations
                        SET last_seen = ?, status = ?, auto_reverted = ?, loop_guarded = ?
                        WHERE id = ?
                        """,
                        (now_ts, status, 1 if v.get("auto_reverted") else 0, 1 if v.get("loop_guarded") else 0, v_id),
                    )
                else:
                    v.setdefault("first_seen", now_ts)
                    v.setdefault("last_seen", now_ts)
                    cur.execute(
                        """
                        INSERT INTO policy_violations
                        (id, rule_id, rule_name, severity, flag_name, environment, message, first_seen, last_seen, status, auto_revert, auto_reverted, loop_guarded, remediation)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            v_id,
                            v["rule_id"],
                            v["rule_name"],
                            v["severity"],
                            v["flag_name"],
                            v["environment"],
                            v["message"],
                            now_ts,
                            now_ts,
                            status,
                            1 if v.get("auto_revert") else 0,
                            1 if v.get("auto_reverted") else 0,
                            1 if v.get("loop_guarded") else 0,
                            remed,
                        ),
                    )

            # Mark previously open violations as resolved if no longer detected
            for old_id, (old_status, _) in existing.items():
                if old_id not in active_ids and old_status == "open":
                    cur.execute(
                        """
                        UPDATE policy_violations
                        SET status = 'resolved', resolved_at = ?
                        WHERE id = ?
                        """,
                        (now_ts, old_id),
                    )
    finally:
        conn.close()


def evaluate_policies(auto_revert_enabled: bool = True) -> dict[str, Any]:
    """Evaluate all YAML policy rules against current database flag snapshots."""
    if settings.flagatlas_public_demo:
        auto_revert_enabled = False
    config = load_policy_config()
    rules = config.get("rules", [])
    violations: list[dict[str, Any]] = []

    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT * FROM flag_snapshots")
        flags = [dict(r) for r in cur.fetchall()]
    finally:
        conn.close()

    flags_by_name = {f["name"]: f for f in flags}

    for rule in rules:
        rule_id = rule.get("id", "unknown_rule")
        name = rule.get("name", rule_id)
        severity = rule.get("severity", "medium")
        rule_type = rule.get("rule_type")
        rule_envs = [e.lower() for e in rule.get("environments", [])]
        auto_revert = bool(rule.get("auto_revert", False))
        max_reverts = int(rule.get("max_reverts_per_window", 2))
        window_sec = float(rule.get("window_seconds", 600))

        # Rule 1: forbid_enabled_in_env (e.g. debug_mode in production)
        if rule_type == "forbid_enabled_in_env":
            patterns = rule.get("flag_patterns", [])
            for f in flags:
                fname = f["name"]
                if any(fnmatch.fnmatch(fname, pat) for pat in patterns):
                    states = json.loads(f["states"]) if f["states"] else {}
                    for env_name, st in states.items():
                        if env_name.lower() in rule_envs and st.get("enabled"):
                            # Violation detected!
                            reverted = False
                            revert_failed = False
                            revert_fail_reason = ""
                            loop_guarded = False
                            fs_id = st.get("id")

                            if auto_revert and auto_revert_enabled and fs_id:
                                if can_auto_revert(rule_id, fname, env_name, max_reverts, window_sec):
                                    # Execute verified live auto-revert via Action Service
                                    try:
                                        actor_name = f"policy:{rule_id}"
                                        prev = preview_action(
                                            feature_state_id=fs_id,
                                            environment=env_name,
                                            enabled=False,
                                            feature_state_value=st.get("feature_state_value"),
                                            reason=f"Policy auto-revert triggered by rule '{rule_id}'",
                                            actor=actor_name,
                                        )
                                        approve_action(prev["diff_id"], prev["diff_hash"], username=actor_name)
                                        apply_action(prev["diff_id"], prev["diff_hash"], username=actor_name)
                                        record_revert_attempt(rule_id, fname, env_name)
                                        reverted = True

                                        append_ledger_entry(
                                            event_type="POLICY_AUTO_REVERT",
                                            actor=actor_name,
                                            environment=env_name,
                                            flag_name=fname,
                                            details={
                                                "rule_id": rule_id,
                                                "rule_name": name,
                                                "action_id": prev["diff_id"],
                                                "diff_hash": prev["diff_hash"],
                                                "message": f"Auto-reverted {fname} in {env_name} to enabled=False",
                                            },
                                        )
                                    except Exception as exc:
                                        revert_failed = True
                                        revert_fail_reason = str(exc)
                                else:
                                    loop_guarded = True

                            violations.append(
                                {
                                    "rule_id": rule_id,
                                    "rule_name": name,
                                    "severity": severity,
                                    "flag_name": fname,
                                    "environment": env_name,
                                    "auto_revert": auto_revert,
                                    "auto_reverted": reverted,
                                    "auto_revert_failed": revert_failed,
                                    "auto_revert_fail_reason": revert_fail_reason,
                                    "loop_guarded": loop_guarded,
                                    "message": f"Debug flag '{fname}' is enabled in {env_name}",
                                    "remediation": rule.get("remediation"),
                                }
                            )

        # Rule 2: requires_flag (B needs A: promo_discount_engine requires new_checkout_flow)
        elif rule_type in ("requires_flag", "invalid_state"):
            target_flag = rule.get("flag")
            req_flag = rule.get("requires")
            if target_flag in flags_by_name and req_flag in flags_by_name:
                t_states = json.loads(flags_by_name[target_flag]["states"]) if flags_by_name[target_flag]["states"] else {}
                r_states = json.loads(flags_by_name[req_flag]["states"]) if flags_by_name[req_flag]["states"] else {}
                for env_name in ("development", "staging", "production"):
                    if env_name in rule_envs:
                        t_on = bool(t_states.get(env_name, {}).get("enabled", False))
                        r_on = bool(r_states.get(env_name, {}).get("enabled", False))
                        if t_on and not r_on:
                            violations.append(
                                {
                                    "rule_id": rule_id,
                                    "rule_name": name,
                                    "severity": severity,
                                    "flag_name": target_flag,
                                    "environment": env_name,
                                    "auto_revert": auto_revert,
                                    "auto_reverted": False,
                                    "loop_guarded": False,
                                    "message": f"'{target_flag}' is enabled in {env_name} but prerequisite '{req_flag}' is disabled",
                                    "remediation": rule.get("remediation"),
                                }
                            )

        # Rule 3: require_approval_and_enabled (payment_auth_required must stay enabled in prod)
        elif rule_type == "require_approval_and_enabled":
            must_be_enabled = list(rule.get("must_be_enabled_flags", []))
            rule_tags = [t.lower() for t in rule.get("tags", [])]
            # Check tagged flags
            if rule_tags:
                for f in flags:
                    f_tags = [str(t.get("label") if isinstance(t, dict) else t).lower() for t in (json.loads(f["tags"]) if f["tags"] else [])]
                    if any(t in f_tags for t in rule_tags) and f["name"] not in must_be_enabled:
                        must_be_enabled.append(f["name"])

            for fname in must_be_enabled:
                if fname in flags_by_name:
                    states = json.loads(flags_by_name[fname]["states"]) if flags_by_name[fname]["states"] else {}
                    for env_name in rule_envs:
                        is_on = bool(states.get(env_name, {}).get("enabled", False))
                        if not is_on:
                            violations.append(
                                {
                                    "rule_id": rule_id,
                                    "rule_name": name,
                                    "severity": severity,
                                    "flag_name": fname,
                                    "environment": env_name,
                                    "auto_revert": auto_revert,
                                    "auto_reverted": False,
                                    "loop_guarded": False,
                                    "message": f"Payment protection flag '{fname}' is disabled in {env_name}",
                                    "remediation": rule.get("remediation"),
                                }
                            )

        # Rule 4: ui_hidden_api_open (admin_panel_ui off while admin_api_guard off)
        elif rule_type == "ui_hidden_api_open":
            ui_flag = rule.get("ui_flag")
            guard_flag = rule.get("api_guard_flag")
            if ui_flag in flags_by_name and guard_flag in flags_by_name:
                u_states = json.loads(flags_by_name[ui_flag]["states"]) if flags_by_name[ui_flag]["states"] else {}
                g_states = json.loads(flags_by_name[guard_flag]["states"]) if flags_by_name[guard_flag]["states"] else {}
                for env_name in rule_envs:
                    u_on = bool(u_states.get(env_name, {}).get("enabled", False))
                    g_on = bool(g_states.get(env_name, {}).get("enabled", False))
                    if (not u_on) and (not g_on):
                        violations.append(
                            {
                                "rule_id": rule_id,
                                "rule_name": name,
                                "severity": severity,
                                "flag_name": guard_flag,
                                "environment": env_name,
                                "auto_revert": auto_revert,
                                "auto_reverted": False,
                                "loop_guarded": False,
                                "message": f"UI-hidden / API-open flaw: '{ui_flag}' is disabled while '{guard_flag}' is also disabled in {env_name}",
                                "remediation": rule.get("remediation"),
                            }
                        )

        # Rule 5: forbid_leaks
        elif rule_type == "forbid_leaks":
            for f in flags:
                fname = f["name"]
                desc = f.get("description") or ""
                states = json.loads(f["states"]) if f["states"] else {}
                leaks = scan_for_leaks(desc, f"flag:{fname}:desc")
                for env_name, st in states.items():
                    if env_name.lower() in rule_envs:
                        val = str(st.get("feature_state_value") or "")
                        leaks.extend(scan_for_leaks(val, f"flag:{fname}:{env_name}"))
                if leaks:
                    violations.append(
                        {
                            "rule_id": rule_id,
                            "rule_name": name,
                            "severity": severity,
                            "flag_name": fname,
                            "environment": "multiple",
                            "auto_revert": auto_revert,
                            "auto_reverted": False,
                            "loop_guarded": False,
                            "message": f"Secret or PII leaks detected in flag '{fname}'",
                            "remediation": rule.get("remediation"),
                        }
                    )

        # Rule 6: forbid_denylist
        elif rule_type == "forbid_denylist":
            for f in flags:
                fname = f["name"]
                desc = f.get("description") or ""
                denylist_hits = check_denylist(fname, desc)
                if denylist_hits:
                    states = json.loads(f["states"]) if f["states"] else {}
                    for env_name in rule_envs:
                        if states.get(env_name, {}).get("enabled"):
                            violations.append(
                                {
                                    "rule_id": rule_id,
                                    "rule_name": name,
                                    "severity": severity,
                                    "flag_name": fname,
                                    "environment": env_name,
                                    "auto_revert": auto_revert,
                                    "auto_reverted": False,
                                    "loop_guarded": False,
                                    "message": f"Unreleased feature codename '{denylist_hits[0]['matched']}' is enabled in {env_name}",
                                    "remediation": {"enabled": False},
                                }
                            )

        # Rule 7: require_owner
        elif rule_type == "require_owner":
            for f in flags:
                fname = f["name"]
                owners = json.loads(f["owners"]) if f["owners"] else []
                states = json.loads(f["states"]) if f["states"] else {}
                if not owners:
                    for env_name in rule_envs:
                        if states.get(env_name, {}).get("enabled"):
                            violations.append(
                                {
                                    "rule_id": rule_id,
                                    "rule_name": name,
                                    "severity": severity,
                                    "flag_name": fname,
                                    "environment": env_name,
                                    "auto_revert": auto_revert,
                                    "auto_reverted": False,
                                    "loop_guarded": False,
                                    "message": f"Active production flag '{fname}' has no assigned owner",
                                    "remediation": {"assign_owner": True},
                                }
                            )

    persist_violations(violations)

    return {
        "disclosure": DISCLOSURE_TEXT,
        "rules": rules,
        "violations": violations,
        "total_violations": len(violations),
    }
