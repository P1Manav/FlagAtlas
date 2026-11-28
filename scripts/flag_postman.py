#!/usr/bin/env python3
"""Flag Postman CLI: Differential response testing for feature flag ON vs OFF states."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def is_localhost(url: str) -> bool:
    try:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower()
        return host in ALLOWED_HOSTS
    except Exception:
        return False


def authenticate(backend_url: str, token: str | None, username: str, password: str | None) -> tuple[str | None, int]:
    """Obtain auth token directly or via /api/auth/login. Returns (token, exit_code)."""
    if token:
        return token.strip(), 0

    if not username:
        username = "admin"
    if password is None:
        password = os.environ.get("FLAGATLAS_ADMIN_PASSWORD")
        if not password:
            env_file = Path(__file__).resolve().parents[1] / ".env"
            if env_file.exists():
                for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                    line = line.strip()
                    if line.startswith("FLAGATLAS_ADMIN_PASSWORD="):
                        password = line.split("=", 1)[1].strip().strip('"').strip("'")
                        break
        if not password:
            print("Error: FLAGATLAS_ADMIN_PASSWORD is required in environment or .env", file=sys.stderr)
            return None, 1

    login_url = f"{backend_url.rstrip('/')}/api/auth/login"
    login_body = json.dumps({"username": username, "password": password}).encode("utf-8")
    req = urllib.request.Request(
        login_url,
        data=login_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                tok = data.get("access_token") or data.get("token")
                if tok:
                    return str(tok), 0
            return None, 2
    except urllib.error.HTTPError as exc:
        print(f"[!] Authentication failed: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        return None, 2
    except Exception as exc:
        print(f"[!] Backend authentication connection error: {exc}", file=sys.stderr)
        return None, 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Flag Postman CLI: Compare HTTP responses with flags enabled vs disabled.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--target",
        "-t",
        required=True,
        help="Target base URL (must be localhost / 127.0.0.1)",
    )
    parser.add_argument(
        "--endpoint",
        "-e",
        default="/products",
        help="API endpoint path to probe (e.g. /products, /payment)",
    )
    parser.add_argument(
        "--flag",
        "-f",
        action="append",
        dest="flags",
        help="Feature flag name to diff (repeatable: -f flag1 -f flag2)",
    )
    parser.add_argument(
        "--backend",
        default=os.environ.get("FLAGATLAS_BACKEND_URL", "http://127.0.0.1:8100"),
        help="FlagAtlas backend URL",
    )
    parser.add_argument(
        "--environment",
        default="development",
        help="Target Flagsmith environment for diff testing",
    )
    parser.add_argument(
        "--token",
        default=os.environ.get("FLAGATLAS_TOKEN"),
        help="Bearer auth token (overrides username/password login)",
    )
    parser.add_argument(
        "--username",
        default=os.environ.get("FLAGATLAS_USERNAME", "admin"),
        help="Admin username for login",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("FLAGATLAS_PASSWORD"),
        help="Admin password for login",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_mode",
        help="Output machine-readable JSON diff",
    )

    args = parser.parse_args(argv)

    if not is_localhost(args.target):
        print(f"Error: Target '{args.target}' is rejected. Flag Postman strictly permits localhost targets.", file=sys.stderr)
        return 1

    flags_to_check = args.flags or ["products_list_enabled"]

    # 1. Authenticate against FlagAtlas backend
    auth_token, auth_code = authenticate(args.backend, args.token, args.username, args.password)
    if auth_code != 0 or not auth_token:
        return auth_code

    results: list[dict[str, Any]] = []
    any_diff_detected = False

    for flag_name in flags_to_check:
        postman_url = f"{args.backend.rstrip('/')}/api/sandbox/postman"
        req_body = json.dumps({
            "target_url": args.target,
            "endpoint": args.endpoint,
            "flag_name": flag_name,
            "environment": args.environment,
        }).encode("utf-8")

        req = urllib.request.Request(
            postman_url,
            data=req_body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {auth_token}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                results.append(data)
                if data.get("diff_detected"):
                    any_diff_detected = True
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                print(f"[!] Authentication rejected by backend: HTTP {exc.code} {exc.reason}", file=sys.stderr)
                return 2
            err_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            print(f"[!] Backend sandbox error (HTTP {exc.code}): {err_body}", file=sys.stderr)
            return 3
        except Exception as exc:
            print(f"[!] Backend request error: {exc}", file=sys.stderr)
            return 3

    if args.json_mode:
        print(json.dumps({"target": args.target, "endpoint": args.endpoint, "results": results}, indent=2))
    else:
        for r in results:
            fname = r.get("flag_name", "unknown")
            b_state = r.get("baseline_state", {})
            t_state = r.get("toggled_state", {})
            j_diff = r.get("json_diff", {})
            h_diff = r.get("header_diff", {})
            diff = r.get("diff_detected", False)
            ledger_ids = r.get("ledger_entry_ids", [])

            b_label = "ENABLED" if b_state.get("enabled") else "DISABLED"
            t_label = "ENABLED" if t_state.get("enabled") else "DISABLED"

            print(f"\n=======================================================")
            print(f"Flag Postman Diff Report: Flag '{fname}'")
            print(f"Target: {r.get('target_url')}{r.get('endpoint')} (Env: {r.get('environment')})")
            print(f"=======================================================")
            print(f"HTTP Status:  Baseline ({b_label}): {b_state.get('status_code')}  <--->  Toggled ({t_label}): {t_state.get('status_code')}")
            print(f"Latency:      Baseline ({b_label}): {b_state.get('latency_ms')}ms <---> Toggled ({t_label}): {t_state.get('latency_ms')}ms")
            print(f"Body Hash:    Baseline ({b_label}): {str(b_state.get('body_hash'))[:12]} <---> Toggled ({t_label}): {str(t_state.get('body_hash'))[:12]}")

            if j_diff.get("is_json"):
                if j_diff.get("changed_keys"):
                    print(f"JSON Body Changed Keys: {j_diff['changed_keys']}")
                if j_diff.get("added_keys"):
                    print(f"JSON Body Added Keys:   {j_diff['added_keys']}")
                if j_diff.get("removed_keys"):
                    print(f"JSON Body Removed Keys: {j_diff['removed_keys']}")
                if not (j_diff.get("changed_keys") or j_diff.get("added_keys") or j_diff.get("removed_keys")):
                    print("JSON Body Keys:         Identical structure")
            else:
                if b_state.get("body_preview") != t_state.get("body_preview"):
                    print(f"Body Preview Diff:")
                    print(f"  [-] Baseline: {b_state.get('body_preview')}")
                    print(f"  [+] Toggled:  {t_state.get('body_preview')}")

            if h_diff.get("changed_headers") or h_diff.get("added_headers") or h_diff.get("removed_headers"):
                print(f"Header Diff:")
                if h_diff.get("changed_headers"):
                    print(f"  Changed: {h_diff['changed_headers']}")
                if h_diff.get("added_headers"):
                    print(f"  Added:   {h_diff['added_headers']}")
                if h_diff.get("removed_headers"):
                    print(f"  Removed: {h_diff['removed_headers']}")

            if ledger_ids:
                id_str = ", ".join(f"#{i}" for i in ledger_ids)
                print(f"[+] State verified restored via Action Service (Ledger Entry IDs: {id_str})")
            else:
                print(f"[+] State restored via Action Service")

            status_str = "DIFFERENCES DETECTED" if diff else "NO DIFFERENCES (IDENTICAL)"
            print(f"Verdict: {status_str}")

    return 4 if any_diff_detected else 0


if __name__ == "__main__":
    sys.exit(main())
