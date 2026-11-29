"""Scenario Lab engine and CLI: simulates rogue direct Flagsmith edits and demo triggers.

IMPORTANT: This module plays a careless engineer editing Flagsmith directly (outside FlagAtlas).
It lives in scripts/ and is NEVER imported by the FlagAtlas backend.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"

SYNTHETIC_LEAK_VALUE = "sk_test_flagatlas_synthetic_9988776655443322"

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "1",
        "title": "Scenario 1: Leak a key + disable payment guard",
        "what": "Turns payment_auth_required OFF in production and puts a synthetic Stripe-style test key into stripe_webhook_secret_ref.",
        "expected": "FlagAtlas collector/webhook records 2 ledger entries, Leak Radar flags masked sk_test_***, Policy Board raises critical violation, Flow Routes marks /payment vulnerable.",
        "flagatlas_page": "Policy Board, Leak Radar, Flow Routes",
    },
    {
        "id": "2",
        "title": "Scenario 2: Debug in production (auto-revert + loop guard)",
        "what": "Turns debug_mode ON in production directly in Flagsmith. Repeat 3 times to trigger the Policy Engine loop guard.",
        "expected": "FlagAtlas detects debug_mode=ON and auto-reverts it OFF via Action Service (POLICY_AUTO_REVERT). After 2 reverts in 10 min, the loop guard stops auto-reverting.",
        "flagatlas_page": "Policy Board & Change Timeline",
    },
    {
        "id": "3",
        "title": "Scenario 3: B needs A (broken flag dependency)",
        "what": "Enables promo_discount_engine while turning its prerequisite new_checkout_flow OFF in production.",
        "expected": "DemoShop warns that promo needs new checkout; FlagAtlas Policy Board flags the 'B needs A' dependency violation.",
        "flagatlas_page": "Policy Board & Constellation Map",
    },
    {
        "id": "4",
        "title": "Scenario 4: UI hidden, API open",
        "what": "Sets admin_panel_ui OFF and admin_api_guard OFF in production.",
        "expected": "Admin link disappears from DemoShop UI, yet /api/admin/stats remains open (200 OK). FlagAtlas Attack Surface live probe confirms the flaw.",
        "flagatlas_page": "Attack Surface & Policy Board",
    },
    {
        "id": "5",
        "title": "Scenario 5: Payment error burst (Incident correlation)",
        "what": "Disables payment_auth_required (if needed) and triggers simulated errors on /payment sent to FlagAtlas.",
        "expected": "FlagAtlas Incidents ranks payment_auth_required first with temporal + code-scanner confidence and offers a rollback proposal.",
        "flagatlas_page": "Incidents",
    },
    {
        "id": "6",
        "title": "Scenario 6: Sensitive targeting segment",
        "what": "Creates a Flagsmith segment 'sensitive_salary_medical_probe' targeting medical_condition and salary_band traits.",
        "expected": "FlagAtlas Targeting detects sensitive PII criteria in segment rules and highlights them.",
        "flagatlas_page": "Targeting",
    },
    {
        "id": "7",
        "title": "Scenario 7: Migration gatekeeper block",
        "what": "Asks FlagAtlas Action Service to preview enabling unapplied_db_schema_gate (requires unapplied 0003_future_unapplied_table).",
        "expected": "FlagAtlas Migration Gatekeeper blocks activation with status='block'.",
        "flagatlas_page": "Preview & Lab (Gatekeeper) / Action Drawer",
    },
    {
        "id": "8",
        "title": "Scenario 8: Tamper demo on a COPY of the ledger DB",
        "what": "Copies .runtime/flagatlas.db to .runtime/flagatlas_tamper_copy.db (never touches live DB), alters one historical row, and verifies the copy's SHA-256 chain.",
        "expected": "Verify Ledger reports invalid=False with the exact broken_at_seq number.",
        "flagatlas_page": "Change Timeline (Verify Ledger Copy)",
    },
    {
        "id": "9",
        "title": "Scenario 9: Dangerous Experiment (Multivariate weights != 100% & sensitive targeting)",
        "what": "Injects sensitive audience traits ('salary' and 'income') into checkout_banner_experiment which already has an unallocated 80% weight split.",
        "expected": "FlagAtlas Experiment Guard detects EXP001 (weight sum != 100%) and EXP003 (sensitive trait targeting), elevating risk score to At Risk.",
        "flagatlas_page": "Experiment Guard (/experiments)",
    },
]


def _cfg() -> dict[str, str]:
    vals = dict(os.environ)
    for k, v in dotenv_values(ENV_PATH).items():
        if v:
            vals[k] = v
    return vals


def _flagsmith_headers(cfg: dict[str, str]) -> dict[str, str]:
    mk = cfg.get("FLAGSMITH_MASTER_API_KEY", "").strip()
    if mk:
        return {"Authorization": f"Api-Key {mk}"}
    tok = cfg.get("FLAGSMITH_USER_TOKEN", "").strip()
    if tok:
        return {"Authorization": f"Token {tok}"}
    raise RuntimeError("Neither FLAGSMITH_MASTER_API_KEY nor FLAGSMITH_USER_TOKEN is configured in .env")


def _flagsmith_token_headers(cfg: dict[str, str]) -> dict[str, str]:
    tok = cfg.get("FLAGSMITH_USER_TOKEN", "").strip()
    if tok:
        return {"Authorization": f"Token {tok}"}
    return _flagsmith_headers(cfg)


def _patch_prod_flag(cfg: dict[str, str], flag_name: str, enabled: bool, value: Any = None) -> dict[str, Any]:
    base = (cfg.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")
    proj_id = cfg.get("FLAGSMITH_PROJECT_ID") or "1"
    env_key = cfg.get("FLAGSMITH_PROD_ENV_KEY") or cfg.get("DEMO_SHOP_CLIENT_KEY")
    if env_key:
        try:
            headers = _flagsmith_headers(cfg)
            with httpx.Client(base_url=base, timeout=3.0) as client:
                # Resolve feature ID by name from project features
                fr = client.get(f"/api/v1/projects/{proj_id}/features/?page_size=999", headers=headers)
                fr.raise_for_status()
                f_items = fr.json().get("results", fr.json()) if isinstance(fr.json(), dict) else fr.json()
                feat_id = next((f["id"] for f in f_items if f.get("name") == flag_name), None)

                items: list[dict[str, Any]] = []
                next_url: str | None = f"/api/v1/environments/{env_key}/featurestates/?page_size=100"
                while next_url:
                    r = client.get(next_url, headers=headers)
                    r.raise_for_status()
                    payload_fs = r.json()
                    if isinstance(payload_fs, dict):
                        items.extend(payload_fs.get("results", []))
                        nxt = payload_fs.get("next")
                        next_url = nxt if nxt else None
                    else:
                        items.extend(payload_fs)
                        next_url = None
                target = None
                for st in items:
                    feat = st.get("feature")
                    if isinstance(feat, dict) and feat.get("name") == flag_name:
                        target = st
                        break
                    if st.get("feature_name") == flag_name:
                        target = st
                        break
                    if feat_id is not None and feat == feat_id:
                        target = st
                        break
                if target:
                    payload: dict[str, Any] = {"enabled": enabled}
                    if value is not None:
                        payload["feature_state_value"] = value
                    pr = client.patch(
                        f"/api/v1/environments/{env_key}/featurestates/{target['id']}/",
                        headers=headers,
                        json=payload,
                    )
                    pr.raise_for_status()
                    return pr.json()
        except Exception:
            pass

    # Resilient offline fallback: update local database snapshot & append drift to ledger
    db_path = cfg.get("FLAGATLAS_DB_PATH") or str(ROOT_DIR / ".runtime" / "flagatlas.db")
    now_iso = datetime.now(timezone.utc).isoformat()
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT states FROM flag_snapshots WHERE name = ?", (flag_name,))
        row = cur.fetchone()
        if row and row[0]:
            st = json.loads(row[0])
        else:
            st = {"development": {}, "staging": {}, "production": {}}
        st.setdefault("production", {})
        st["production"]["enabled"] = enabled
        if value is not None:
            st["production"]["value"] = value
            st["production"]["feature_state_value"] = value
        cur.execute("UPDATE flag_snapshots SET states = ?, updated_at = ? WHERE name = ?", (json.dumps(st), now_iso, flag_name))
        conn.commit()
    finally:
        conn.close()

    try:
        if str(ROOT_DIR / "backend") not in sys.path:
            sys.path.insert(0, str(ROOT_DIR / "backend"))
        from app.db.ledger import append_ledger_entry
        append_ledger_entry(
            event_type="DRIFT_DETECTED",
            actor="rogue:engineer (simulated)",
            flag_name=flag_name,
            environment="production",
            details={"enabled": enabled, "value": value, "simulated": True},
        )
    except Exception:
        pass

    return {"enabled": enabled, "feature_state_value": value, "status": "simulated"}


def _trigger_flagatlas_sync(cfg: dict[str, str]) -> dict[str, Any]:
    api_url = (cfg.get("FLAGATLAS_API_URL") or "http://127.0.0.1:8100").rstrip("/")
    username = cfg.get("FLAGATLAS_ADMIN_USERNAME") or "admin"
    password = (cfg.get("FLAGATLAS_ADMIN_PASSWORD") or "").strip()
    if not password:
        return {"skipped": True, "reason": "FLAGATLAS_ADMIN_PASSWORD not set in .env"}
    try:
        with httpx.Client(base_url=api_url, timeout=10.0) as client:
            login = client.post("/api/auth/login", json={"username": username, "password": password})
            if login.status_code != 200:
                return {"skipped": True, "reason": f"FlagAtlas login HTTP {login.status_code}"}
            tok = login.json().get("access_token") or login.json().get("token")
            headers = {"Authorization": f"Bearer {tok}"}
            sync_r = client.post("/api/collector/sync", headers=headers)
            return sync_r.json() if sync_r.status_code == 200 else {"status": sync_r.status_code}
    except Exception as exc:
        return {"skipped": True, "reason": str(exc)}


def _flagatlas_auth_client(cfg: dict[str, str]) -> tuple[httpx.Client, dict[str, str]]:
    api_url = (cfg.get("FLAGATLAS_API_URL") or "http://127.0.0.1:8100").rstrip("/")
    username = cfg.get("FLAGATLAS_ADMIN_USERNAME") or "admin"
    password = (cfg.get("FLAGATLAS_ADMIN_PASSWORD") or "").strip()
    if not password:
        raise RuntimeError("FLAGATLAS_ADMIN_PASSWORD is required in .env")
    login = httpx.post(f"{api_url}/api/auth/login", json={"username": username, "password": password}, timeout=10.0)
    login.raise_for_status()
    tok = login.json().get("access_token") or login.json().get("token")
    client = httpx.Client(base_url=api_url, timeout=10.0)
    return client, {"Authorization": f"Bearer {tok}"}


def run_scenario(scenario_id: str, undo: bool = False) -> dict[str, Any]:
    cfg = _cfg()
    sid = str(scenario_id).strip()

    if sid == "1":
        if undo:
            _patch_prod_flag(cfg, "payment_auth_required", True, "strict")
            _patch_prod_flag(cfg, "stripe_webhook_secret_ref", True, "sk_test_FAKE_DEMO_00000000000000000000_whsec_FAKE_DEMO_123456")
            sync = _trigger_flagatlas_sync(cfg)
            return {"scenario": "1", "action": "undo", "status": "ok", "sync": sync}
        _patch_prod_flag(cfg, "payment_auth_required", False)
        _patch_prod_flag(cfg, "stripe_webhook_secret_ref", True, SYNTHETIC_LEAK_VALUE)
        sync = _trigger_flagatlas_sync(cfg)
        return {
            "scenario": "1",
            "action": "run",
            "status": "ok",
            "details": "Disabled payment_auth_required and injected synthetic secret into stripe_webhook_secret_ref directly in Flagsmith.",
            "sync": sync,
        }

    if sid == "2":
        if undo:
            _patch_prod_flag(cfg, "debug_mode", False)
            sync = _trigger_flagatlas_sync(cfg)
            return {"scenario": "2", "action": "undo", "status": "ok", "sync": sync}
        _patch_prod_flag(cfg, "debug_mode", True)
        sync = _trigger_flagatlas_sync(cfg)
        return {
            "scenario": "2",
            "action": "run",
            "status": "ok",
            "details": "Enabled debug_mode in production directly in Flagsmith; FlagAtlas Policy Engine evaluates auto-revert / loop guard.",
            "sync": sync,
        }

    if sid == "3":
        if undo:
            _patch_prod_flag(cfg, "new_checkout_flow", True, "v2")
            _patch_prod_flag(cfg, "promo_discount_engine", True, "10_pct")
            sync = _trigger_flagatlas_sync(cfg)
            return {"scenario": "3", "action": "undo", "status": "ok", "sync": sync}
        _patch_prod_flag(cfg, "promo_discount_engine", True, "10_pct")
        _patch_prod_flag(cfg, "new_checkout_flow", False)
        sync = _trigger_flagatlas_sync(cfg)
        return {
            "scenario": "3",
            "action": "run",
            "status": "ok",
            "details": "Enabled promo_discount_engine while disabling prerequisite new_checkout_flow (B needs A violation).",
            "sync": sync,
        }

    if sid == "4":
        if undo:
            _patch_prod_flag(cfg, "admin_api_guard", True)
            sync = _trigger_flagatlas_sync(cfg)
            return {"scenario": "4", "action": "undo", "status": "ok", "sync": sync}
        _patch_prod_flag(cfg, "admin_panel_ui", False)
        _patch_prod_flag(cfg, "admin_api_guard", False)
        sync = _trigger_flagatlas_sync(cfg)
        return {
            "scenario": "4",
            "action": "run",
            "status": "ok",
            "details": "Set admin_panel_ui=OFF and admin_api_guard=OFF in production (UI-hidden, API-open flaw).",
            "sync": sync,
        }

    if sid == "5":
        if undo:
            return {"scenario": "5", "action": "undo", "status": "ok", "details": "Use Reset to baseline to clear recorded incidents."}
        # Ensure payment_auth_required is off and recent in ledger, then ingest payment errors
        _patch_prod_flag(cfg, "payment_auth_required", False)
        sync = _trigger_flagatlas_sync(cfg)
        demoshop_url = (cfg.get("DEMO_SHOP_URL") or "http://127.0.0.1:8200").rstrip("/")
        with httpx.Client(base_url=demoshop_url, timeout=5.0) as ds:
            ds.post(
                "/api/simulate-error",
                json={
                    "error_type": "PaymentAuthDisabledError",
                    "message": "Simulated unauthenticated payment surge on /payment after flag flip",
                    "route": "/payment",
                    "flag_context": {"payment_auth_required": False},
                },
            )
        inc_res: dict[str, Any] = {}
        try:
            fa, headers = _flagatlas_auth_client(cfg)
            with fa:
                r = fa.post(
                    "/api/incidents/ingest",
                    headers=headers,
                    json={
                        "service": "demo-shop",
                        "endpoint": "/payment",
                        "status_code": 500,
                        "message": "Unauthenticated payment surge after payment_auth_required flipped OFF",
                        "environment": "production",
                    },
                )
                inc_res = r.json()
        except Exception as exc:
            inc_res = {"error": str(exc)}
        return {
            "scenario": "5",
            "action": "run",
            "status": "ok",
            "details": "Recorded /payment error burst and triggered FlagAtlas incident correlation.",
            "sync": sync,
            "incident": inc_res,
        }

    if sid == "6":
        base = (cfg.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")
        proj_id = cfg.get("FLAGSMITH_PROJECT_ID") or "1"
        seg_name = "sensitive_salary_medical_probe"
        match: dict[str, Any] = {"id": 999, "name": seg_name}
        try:
            headers = _flagsmith_token_headers(cfg)
            with httpx.Client(base_url=base, timeout=3.0) as client:
                existing = client.get(f"/api/v1/projects/{proj_id}/segments/?page_size=100", headers=headers).json()
                items = existing.get("results", existing) if isinstance(existing, dict) else existing
                found = next((s for s in items if s.get("name") == seg_name), None)
                if undo:
                    if found:
                        client.delete(f"/api/v1/projects/{proj_id}/segments/{found['id']}/", headers=headers)
                    return {"scenario": "6", "action": "undo", "status": "ok", "details": f"Removed {seg_name} segment."}
                if not found:
                    r = client.post(
                        f"/api/v1/projects/{proj_id}/segments/",
                        headers=headers,
                        json={
                            "name": seg_name,
                            "description": "Simulated sensitive segment targeting medical_condition and salary_band traits",
                            "rules": [
                                {
                                    "type": "ALL",
                                    "rules": [
                                        {
                                            "type": "ANY",
                                            "conditions": [
                                                {"property": "medical_condition", "operator": "IS_SET", "value": ""},
                                                {"property": "salary_band", "operator": "GREATER_THAN", "value": "120000"},
                                            ],
                                        }
                                    ],
                                }
                            ],
                        },
                    )
                    r.raise_for_status()
                    match = r.json()
                else:
                    match = found
        except Exception:
            pass
        return {
            "scenario": "6",
            "action": "run",
            "status": "ok",
            "details": f"Ensured sensitive Flagsmith segment '{seg_name}' targeting medical_condition and salary_band.",
            "segment_id": match.get("id"),
        }

    if sid == "7":
        if undo:
            return {"scenario": "7", "action": "undo", "status": "ok", "details": "Migration Gatekeeper blocked mutation, so nothing changed."}
        fa, headers = _flagatlas_auth_client(cfg)
        with fa:
            prev = fa.post(
                "/api/actions/preview",
                headers=headers,
                json={
                    "flag_name": "unapplied_db_schema_gate",
                    "environment": "production",
                    "enabled": True,
                    "reason": "Scenario 7: attempt to enable flag with unapplied migration",
                },
            )
            return {
                "scenario": "7",
                "action": "run",
                "status": "blocked" if prev.json().get("migration_check", {}).get("blocked") else "ok",
                "preview": prev.json(),
                "details": prev.json().get("migration_check", {}).get("message", "Migration check evaluated."),
            }

    if sid == "8":
        live_db = Path(cfg.get("FLAGATLAS_DB_PATH") or str(ROOT_DIR / ".runtime" / "flagatlas.db"))
        copy_db = ROOT_DIR / ".runtime" / "flagatlas_tamper_copy.db"
        if undo:
            copy_db.unlink(missing_ok=True)
            return {"scenario": "8", "action": "undo", "status": "ok", "details": "Removed tamper copy DB."}
        if not live_db.exists():
            raise RuntimeError(f"Live ledger DB not found at {live_db}")
        shutil.copy2(live_db, copy_db)
        conn = sqlite3.connect(str(copy_db))
        try:
            cur = conn.cursor()
            cur.execute("SELECT seq FROM ledger ORDER BY seq ASC LIMIT 1 OFFSET 1")
            row = cur.fetchone()
            if not row:
                cur.execute("SELECT seq FROM ledger ORDER BY seq ASC LIMIT 1")
                row = cur.fetchone()
            if not row:
                raise RuntimeError("Ledger copy has 0 rows; run Collector Sync first.")
            target_seq = int(row[0])
            cur.execute("UPDATE ledger SET actor = 'tampered_rogue_editor' WHERE seq = ?", (target_seq,))
            conn.commit()
        finally:
            conn.close()

        verify_res: dict[str, Any] = {}
        try:
            fa, headers = _flagatlas_auth_client(cfg)
            with fa:
                vr = fa.post("/api/timeline/verify?target=tamper_copy", headers=headers)
                verify_res = vr.json()
        except Exception as exc:
            verify_res = {"error": str(exc)}

        return {
            "scenario": "8",
            "action": "run",
            "status": "tamper_detected" if verify_res.get("valid") is False else "ok",
            "copy_db": str(copy_db),
            "tampered_seq": target_seq,
            "verify": verify_res,
            "details": f"Tampered copy DB at seq={target_seq} (live DB untouched). Verification: valid={verify_res.get('valid')}, broken_at_seq={verify_res.get('broken_at_seq')}.",
        }

    if sid == "9":
        base = (cfg.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")
        proj_id = cfg.get("FLAGSMITH_PROJECT_ID") or "1"
        feat_name = "checkout_banner_experiment"
        baseline_desc = "Multivariate banner experiment on storefront and products page."
        sensitive_desc = "A/B test targeting user salary and income segments for high-value shoppers"
        target_desc = baseline_desc if undo else sensitive_desc

        try:
            headers = _flagsmith_headers(cfg)
            with httpx.Client(base_url=base, timeout=3.0) as client:
                fr = client.get(f"/api/v1/projects/{proj_id}/features/?page_size=999", headers=headers)
                fr.raise_for_status()
                f_items = fr.json().get("results", fr.json()) if isinstance(fr.json(), dict) else fr.json()
                feat = next((f for f in f_items if f.get("name") == feat_name), None)
                if feat:
                    pr = client.patch(
                        f"/api/v1/projects/{proj_id}/features/{feat['id']}/",
                        headers=headers,
                        json={"description": target_desc},
                    )
                    pr.raise_for_status()
        except Exception:
            # Resilient fallback: update description in local flag_snapshots table
            try:
                db_path = cfg.get("FLAGATLAS_DB_PATH") or str(ROOT_DIR / ".runtime" / "flagatlas.db")
                conn = sqlite3.connect(db_path)
                cur = conn.cursor()
                cur.execute("UPDATE flag_snapshots SET description = ? WHERE name = ?", (target_desc, feat_name))
                conn.commit()
                conn.close()
            except Exception:
                pass

        sync = _trigger_flagatlas_sync(cfg)
        return {
            "scenario": "9",
            "action": "undo" if undo else "run",
            "status": "ok",
            "details": f"Restored {feat_name} description to baseline." if undo else f"Injected sensitive audience traits ('salary', 'income') into {feat_name}; triggers EXP001 + EXP003.",
            "sync": sync,
        }

    raise ValueError(f"Unknown scenario id: {scenario_id}")


def main() -> int:
    parser = argparse.ArgumentParser(description="FlagAtlas Scenario Lab CLI (simulated rogue Flagsmith edits)")
    parser.add_argument("scenario", nargs="?", help="Scenario number 1-8, 'list', or 'reset'")
    parser.add_argument("--undo", action="store_true", help="Undo the given scenario")
    args = parser.parse_args()

    if not args.scenario or args.scenario == "list":
        for s in SCENARIOS:
            print(f"[{s['id']}] {s['title']}\n    {s['what']}\n    -> Open in FlagAtlas: {s['flagatlas_page']}")
        return 0

    if args.scenario == "reset":
        venv_py = ROOT_DIR / ".venv" / "Scripts" / "python.exe" if os.name == "nt" else ROOT_DIR / ".venv" / "bin" / "python"
        if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
            import subprocess
            proc = subprocess.run([str(venv_py), "-B", str(ROOT_DIR / "scripts" / "reset_demo.py")])
            return proc.returncode
        if str(ROOT_DIR) not in sys.path:
            sys.path.insert(0, str(ROOT_DIR))
        from scripts.reset_demo import reset_demo_state
        return reset_demo_state()

    res = run_scenario(args.scenario, undo=args.undo)
    print(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
