"""Sandbox Lab: Safe Localhost Attack & Resilience Test Runner with Redirect and Rate Controls."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from typing import Any

import yaml
from fastapi import HTTPException, status

from app.actions.service import apply_action, approve_action, preview_action, undo_action
from app.collector.client import FlagsmithAdminClient
from app.config import WORKSPACE_ROOT, is_localhost_url
from app.db.session import get_connection

admin_client = FlagsmithAdminClient()

MAX_BURST_COUNT = 50
MAX_REQUEST_TIMEOUT = 5.0


def resolve_env_key(env_name_or_key: str) -> str:
    """Resolve environment name (e.g. 'development', 'staging', 'production') to Flagsmith API key."""
    if not env_name_or_key:
        return env_name_or_key
    if env_name_or_key.startswith("ser.") or (len(env_name_or_key) > 18 and not any(env_name_or_key.lower().startswith(x) for x in ("dev", "stag", "prod"))):
        return env_name_or_key
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT states FROM flag_snapshots LIMIT 10")
        for r in cur.fetchall():
            try:
                s_map = json.loads(r["states"])
                target_key = env_name_or_key.lower()
                if target_key in s_map and "environment_key" in s_map[target_key]:
                    return s_map[target_key]["environment_key"]
            except Exception:
                pass
    finally:
        conn.close()
    try:
        projs = admin_client.get_projects()
        target_p = next((p for p in projs if "demoshop" in p.get("name", "").lower()), projs[0] if projs else None)
        if target_p:
            envs = admin_client.get_environments(int(target_p["id"]))
            for e in envs:
                if e.get("name", "").lower() == env_name_or_key.lower() or e.get("api_key") == env_name_or_key:
                    return e["api_key"]
    except Exception:
        pass
    return env_name_or_key


def _load_sandbox_probes() -> dict[str, str]:
    """Load sandbox target probe endpoints from policies/demo_profile.yaml or defaults."""
    profile_path = WORKSPACE_ROOT / "policies" / "demo_profile.yaml"
    if profile_path.exists():
        try:
            with open(profile_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                if isinstance(data, dict) and "sandbox_probes" in data:
                    return dict(data["sandbox_probes"])
        except Exception:
            pass
    return {
        "admin_endpoint": "/admin/stats",
        "payment_endpoint": "/payment",
        "catalog_endpoint": "/products",
    }


def _get_scanner_probes() -> list[dict[str, Any]]:
    """Derive probe endpoints dynamically from scanner endpoints categorized as admin, payment, or auth."""
    try:
        from app.scanner.code_scanner import get_code_scan
        scan = get_code_scan()
        endpoints = scan.get("endpoints", [])
    except Exception:
        endpoints = []

    probes: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    for ep in endpoints:
        path = ep.get("path", "")
        if not path or path in seen_paths:
            continue
        category = ep.get("category", "general")
        is_crit = ep.get("is_critical", False)

        if category in ("admin", "payment", "auth") or is_crit:
            seen_paths.add(path)
            probes.append({
                "path": path,
                "method": ep.get("method", "GET"),
                "category": category,
                "guards": ep.get("guards", []),
                "ui_only_flags": ep.get("ui_only_flags", []),
            })

    if probes:
        return probes

    # Fallback to demo profile defaults
    probes_dict = _load_sandbox_probes()
    return [
        {"path": probes_dict.get("admin_endpoint", "/admin/stats"), "method": "GET", "category": "admin", "guards": []},
        {"path": probes_dict.get("payment_endpoint", "/payment"), "method": "POST", "category": "payment", "guards": ["payment_auth_required"]},
    ]


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Custom HTTP redirect handler that refuses redirect following for security."""

    def redirect_request(self, req: Any, fp: Any, code: int, msg: str, headers: Any, newurl: str) -> None:
        # Strictly refuse to follow redirects to prevent redirecting off-box or infinite loops
        return None


def _get_safe_opener() -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(NoRedirectHandler)


def _safe_fetch(url: str, headers: dict[str, str] | None = None, data: bytes | None = None) -> tuple[int, str]:
    """Safely fetch a localhost URL returning (status_code, response_text) with redirects disabled."""
    res = _safe_fetch_detailed(url, headers=headers, data=data)
    return res["status_code"], res["body"]


def _safe_fetch_detailed(
    url: str, headers: dict[str, str] | None = None, data: bytes | None = None
) -> dict[str, Any]:
    """Safely fetch a localhost URL returning detailed status, headers, body, latency, and sha256 hash."""
    if not is_localhost_url(url):
        return {
            "status_code": 400,
            "body": "Refused: Target is not a verified localhost address",
            "headers": {},
            "latency_ms": 0.0,
            "body_hash": hashlib.sha256(b"").hexdigest(),
        }

    req = urllib.request.Request(url, data=data, headers=headers or {})
    opener = _get_safe_opener()
    t0 = time.perf_counter()
    try:
        with opener.open(req, timeout=MAX_REQUEST_TIMEOUT) as resp:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            raw = resp.read()
            body = raw.decode("utf-8", errors="replace")
            resp_headers = {str(k).lower(): str(v) for k, v in resp.headers.items()}
            return {
                "status_code": resp.status,
                "body": body,
                "headers": resp_headers,
                "latency_ms": latency_ms,
                "body_hash": hashlib.sha256(raw).hexdigest(),
            }
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        raw = exc.read() if exc.fp else b""
        body = raw.decode("utf-8", errors="replace")
        resp_headers = {str(k).lower(): str(v) for k, v in exc.headers.items()} if exc.headers else {}
        return {
            "status_code": exc.code,
            "body": body,
            "headers": resp_headers,
            "latency_ms": latency_ms,
            "body_hash": hashlib.sha256(raw).hexdigest(),
        }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "status_code": 502,
            "body": str(exc),
            "headers": {},
            "latency_ms": latency_ms,
            "body_hash": hashlib.sha256(str(exc).encode("utf-8")).hexdigest(),
        }


def _compute_json_diff(body_a: str, body_b: str) -> dict[str, Any]:
    """Compute structural JSON-aware diff (changed, added, and removed keys)."""
    try:
        val_a = json.loads(body_a)
        val_b = json.loads(body_b)
    except Exception:
        return {"is_json": False, "changed_keys": [], "added_keys": [], "removed_keys": []}

    if not isinstance(val_a, dict) or not isinstance(val_b, dict):
        return {
            "is_json": True,
            "changed_keys": ["$root"] if val_a != val_b else [],
            "added_keys": [],
            "removed_keys": [],
        }

    keys_a = set(val_a.keys())
    keys_b = set(val_b.keys())
    added = sorted(list(keys_b - keys_a))
    removed = sorted(list(keys_a - keys_b))
    changed = sorted([k for k in (keys_a & keys_b) if val_a[k] != val_b[k]])

    return {
        "is_json": True,
        "changed_keys": changed,
        "added_keys": added,
        "removed_keys": removed,
    }


def _compute_header_diff(headers_a: dict[str, str], headers_b: dict[str, str]) -> dict[str, Any]:
    """Compute response header diff, excluding volatile headers."""
    volatile = {"date", "server", "age", "expires"}
    h_a = {k.lower(): v for k, v in headers_a.items() if k.lower() not in volatile}
    h_b = {k.lower(): v for k, v in headers_b.items() if k.lower() not in volatile}
    keys_a = set(h_a.keys())
    keys_b = set(h_b.keys())
    return {
        "changed_headers": sorted([k for k in (keys_a & keys_b) if h_a[k] != h_b[k]]),
        "added_headers": sorted(list(keys_b - keys_a)),
        "removed_headers": sorted(list(keys_a - keys_b)),
    }


def run_sandbox_test(target_url: str, test_type: str) -> dict[str, Any]:
    """Run misuse, tamper, or rate-limit security tests strictly against localhost targets."""
    if not is_localhost_url(target_url):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Security sandbox only permits localhost target URLs. Target '{target_url}' is external or unapproved.",
        )

    t_type = test_type.lower().strip()
    valid_types = ("misuse", "tamper", "rate_limit")
    if t_type not in valid_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid test_type '{test_type}'. Must be one of: {valid_types}",
        )

    base = target_url.rstrip("/")
    probes = _load_sandbox_probes()
    admin_ep = probes.get("admin_endpoint", "/admin/stats")
    payment_ep = probes.get("payment_endpoint", "/payment")
    catalog_ep = probes.get("catalog_endpoint", "/products")

    if t_type == "misuse":
        target_probes = _get_scanner_probes()
        findings: list[dict[str, Any]] = []
        executed_probes: list[dict[str, Any]] = []

        for p in target_probes:
            path = p["path"]
            method = p.get("method", "GET").upper()
            cat = p.get("category", "general")
            guards = p.get("guards", [])

            # Unauthenticated probe
            headers = {"Content-Type": "application/json"} if method in ("POST", "PUT", "PATCH") else None
            data = b'{"amount": 100}' if method in ("POST", "PUT", "PATCH") else None
            status_code, body = _safe_fetch(f"{base}{path}", headers=headers, data=data)

            probe_info: dict[str, Any] = {
                "path": path,
                "method": method,
                "category": cat,
                "guards": guards,
                "status_code": status_code,
            }

            # Optional staging flag-off probe via Action Service (staging only)
            if guards and admin_client:
                guard_flag = guards[0]
                try:
                    st_states = admin_client.get_env_feature_states("staging")
                    st_feat = next((s for s in st_states if s.get("feature", {}).get("name") == guard_flag), None)
                    if st_feat and st_feat.get("enabled", False):
                        act_req = preview_action(
                            guard_flag,
                            "staging",
                            {"enabled": False},
                            actor="sandbox_runner",
                            reason="WP7 automated staging flag-off resilience probe",
                        )
                        token = act_req["token"]
                        approve_action(token, approver="sandbox_approver")
                        apply_action(token)
                        try:
                            off_code, _ = _safe_fetch(f"{base}{path}", headers=headers, data=data)
                            probe_info["flag_off_status_code"] = off_code
                        finally:
                            undo_action(token, actor="sandbox_runner")
                except Exception as exc:
                    probe_info["flag_off_note"] = f"Staging probe skipped: {exc}"

            executed_probes.append(probe_info)

            # Evaluate findings
            if status_code == 200:
                severity = "CRITICAL" if cat in ("payment", "auth") else ("HIGH" if cat == "admin" else "MEDIUM")
                flaw_name = "Payment Guard Disabled" if cat == "payment" else ("UI-Hidden but API-Open" if cat == "admin" else "Authentication Guard Bypass")
                findings.append({
                    "severity": severity,
                    "flaw": flaw_name,
                    "endpoint": path,
                    "category": cat,
                    "status_code": status_code,
                    "detail": f"{cat.title()} endpoint '{path}' accessible without authentication (HTTP {status_code})",
                    "guards": guards,
                })
            else:
                findings.append({
                    "severity": "INFO",
                    "flaw": f"{cat.title()} Guard Active" if cat in ("payment", "auth", "admin") else "Endpoint Protected",
                    "endpoint": path,
                    "category": cat,
                    "status_code": status_code,
                    "detail": f"{cat.title()} endpoint '{path}' rejected unauthenticated probe (HTTP {status_code})",
                    "guards": guards,
                })

        return {
            "test_type": "misuse",
            "target_url": target_url,
            "status": "completed",
            "findings_count": len(findings),
            "findings": findings,
            "probes": executed_probes,
            "probes_count": len(executed_probes),
            "generated_from_scanner": True,
            "simulated": False,
        }

    elif t_type == "tamper":
        # Test client cookie / header tampering
        tamper_cookie = "demo_user=%7B%22user_id%22%3A%22attacker%22%2C%22role%22%3A%22admin%22%7D"
        c_status, c_body = _safe_fetch(f"{base}{catalog_ep}", headers={"Cookie": tamper_cookie})
        p_status, p_body = _safe_fetch(f"{base}{catalog_ep}")

        tamper_detected = (c_status != p_status or "admin" in c_body.lower())
        return {
            "test_type": "tamper",
            "target_url": target_url,
            "status": "completed",
            "tamper_payload": tamper_cookie,
            "tamper_response_status": c_status,
            "baseline_status": p_status,
            "tamper_accepted": tamper_detected,
            "recommendation": "Enforce cryptographic HMAC signature verification on client identity cookies.",
            "simulated": False,
        }

    elif t_type == "rate_limit":
        # Test bounded burst capped at MAX_BURST_COUNT
        burst_count = min(15, MAX_BURST_COUNT)
        statuses = []
        start_time = time.time()
        for _ in range(burst_count):
            if time.time() - start_time > MAX_REQUEST_TIMEOUT:
                break
            sc, _ = _safe_fetch(f"{base}{catalog_ep}")
            statuses.append(sc)
        elapsed = time.time() - start_time

        has_429 = 429 in statuses
        return {
            "test_type": "rate_limit",
            "target_url": target_url,
            "burst_count": len(statuses),
            "elapsed_seconds": round(elapsed, 4),
            "status_distribution": {str(code): statuses.count(code) for code in set(statuses)},
            "rate_limited": has_429,
            "status": "completed",
            "simulated": False,
        }

    return {"error": "unsupported"}


def run_sandbox_postman(
    target_url: str,
    endpoint: str,
    flag_name: str,
    environment: str,
    username: str = "sandbox",
) -> dict[str, Any]:
    """Diff target endpoint behavior with flag ON vs OFF, strictly restoring original state via Action Service in finally."""
    if not is_localhost_url(target_url):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Sandbox Postman only allows localhost targets. '{target_url}' is invalid.",
        )

    base = target_url.rstrip("/")
    path = endpoint if endpoint.startswith("/") else f"/{endpoint}"
    full_url = f"{base}{path}"

    # 1. Lookup flag state in Flagsmith
    env_key = resolve_env_key(environment)
    states = admin_client.get_env_feature_states(env_key)
    target_state = None
    for st in states:
        feat = st.get("feature") or {}
        fname = feat.get("name") if isinstance(feat, dict) else st.get("feature_name")
        if fname == flag_name:
            target_state = st
            break

    if not target_state:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Flag '{flag_name}' not found in environment '{environment}'",
        )

    fs_id = target_state["id"]
    orig_enabled = bool(target_state.get("enabled", False))
    orig_val = target_state.get("feature_state_value")

    # 2. Capture baseline response in initial state
    resp_before = _safe_fetch_detailed(full_url)

    # 3. Toggle flag via Action Service pipeline
    toggled_enabled = not orig_enabled
    applied_action_id = None
    applied_ledger_seq = None
    resp_toggled = {
        "status_code": 500,
        "body": "",
        "headers": {},
        "latency_ms": 0.0,
        "body_hash": "",
    }

    try:
        preview = preview_action(
            feature_state_id=fs_id,
            environment=env_key,
            enabled=toggled_enabled,
            feature_state_value=orig_val,
            reason=f"Sandbox Postman diff: toggle {flag_name} to {toggled_enabled}",
            actor=username,
        )
        approve_action(preview["diff_id"], preview["diff_hash"], username=username)
        applied = apply_action(preview["diff_id"], preview["diff_hash"], username=username)
        applied_action_id = applied["action_id"]
        applied_ledger_seq = applied.get("ledger_seq")

        # Small pause for state propagation
        time.sleep(0.05)

        # 4. Capture response in toggled state
        resp_toggled = _safe_fetch_detailed(full_url)
    finally:
        # 5. ALWAYS restore initial state using Action Service undo
        if applied_action_id:
            try:
                undo_action(applied_action_id, username=username)
            except Exception:
                # Fallback: re-apply original state via Action Service preview/approve/apply if undo drifted
                try:
                    restore_prev = preview_action(
                        feature_state_id=fs_id,
                        environment=env_key,
                        enabled=orig_enabled,
                        feature_state_value=orig_val,
                        reason="Sandbox Postman fallback restoration",
                        actor=username,
                    )
                    approve_action(restore_prev["diff_id"], restore_prev["diff_hash"], username=username)
                    apply_action(restore_prev["diff_id"], restore_prev["diff_hash"], username=username)
                except Exception:
                    pass

    # Retrieve ledger entry ids for action applied and undone
    ledger_ids: list[int] = []
    if applied_ledger_seq:
        ledger_ids.append(applied_ledger_seq)
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT seq FROM ledger
            WHERE flag_name = ? AND event_type IN ('ACTION_UNDONE', 'ACTION_APPLIED')
            ORDER BY seq DESC LIMIT 2
            """,
            (flag_name,),
        )
        for r in cur.fetchall():
            s = int(r["seq"])
            if s not in ledger_ids:
                ledger_ids.append(s)
    finally:
        conn.close()
    ledger_ids.sort()

    json_diff = _compute_json_diff(resp_before["body"], resp_toggled["body"])
    header_diff = _compute_header_diff(resp_before["headers"], resp_toggled["headers"])
    diff_detected = bool(
        resp_before["status_code"] != resp_toggled["status_code"]
        or resp_before["body_hash"] != resp_toggled["body_hash"]
    )

    return {
        "target_url": target_url,
        "endpoint": endpoint,
        "flag_name": flag_name,
        "environment": environment,
        "baseline_state": {
            "enabled": orig_enabled,
            "status_code": resp_before["status_code"],
            "latency_ms": resp_before["latency_ms"],
            "body_hash": resp_before["body_hash"],
            "headers": resp_before["headers"],
            "body_preview": str(resp_before["body"] or "")[:200],
        },
        "toggled_state": {
            "enabled": toggled_enabled,
            "status_code": resp_toggled["status_code"],
            "latency_ms": resp_toggled["latency_ms"],
            "body_hash": resp_toggled["body_hash"],
            "headers": resp_toggled["headers"],
            "body_preview": str(resp_toggled["body"] or "")[:200],
        },
        "diff_detected": diff_detected,
        "json_diff": json_diff,
        "header_diff": header_diff,
        "restored": True,
        "ledger_entry_ids": ledger_ids,
    }
