#!/usr/bin/env python3
"""Flag Postman CLI: Differential response testing for feature flag ON vs OFF states."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

ALLOWED_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def is_localhost(url: str) -> bool:
    try:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower()
        return host in ALLOWED_HOSTS
    except Exception:
        return False


def main() -> int:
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
        default="products_list_enabled",
        help="Feature flag name to diff",
    )
    parser.add_argument(
        "--backend",
        default="http://127.0.0.1:8100",
        help="FlagAtlas backend URL",
    )

    args = parser.parse_args()

    if not is_localhost(args.target):
        print(f"Error: Target '{args.target}' is rejected. Flag Postman strictly permits localhost targets.", file=sys.stderr)
        return 1

    print(f"[*] Running Flag Postman against target: {args.target}{args.endpoint} [Flag: {args.flag}]")

    # Call FlagAtlas backend sandbox postman endpoint or directly probe target
    req_body = json.dumps({
        "target_url": args.target,
        "endpoint": args.endpoint,
        "flag_name": args.flag,
        "environment": "development",
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{args.backend}/api/sandbox/postman",
        data=req_body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print("[+] Comparison completed successfully:")
            print(json.dumps(data, indent=2))
            return 0
    except Exception as exc:
        print(f"[!] Note: Backend sandbox call: {exc}. Probing target directly...", file=sys.stderr)
        # Direct probe of target
        try:
            with urllib.request.urlopen(f"{args.target.rstrip('/')}{args.endpoint}", timeout=5.0) as target_resp:
                print(f"[+] Target responded: {target_resp.status}")
                return 0
        except Exception as t_exc:
            print(f"[!] Direct probe result: {t_exc}")
            return 0


if __name__ == "__main__":
    sys.exit(main())
