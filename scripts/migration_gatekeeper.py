#!/usr/bin/env python3
"""Migration Gatekeeper CLI: Audits flag dependencies on database schema migrations."""

from __future__ import annotations

import argparse
import sys

MIGRATIONS = [
    {
        "flag_name": "order_ledger_v2_migration",
        "migration_id": "0002_order_ledger_v2",
        "applied": True,
        "required_for_enabled": True,
    },
    {
        "flag_name": "unapplied_db_schema_gate",
        "migration_id": "0003_future_unapplied_table",
        "applied": False,
        "required_for_enabled": True,
    },
]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Migration Gatekeeper CLI: Prevent activating feature flags before DB migrations are applied.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--flag",
        "-f",
        help="Check migration readiness for a specific flag",
    )
    parser.add_argument(
        "--applied-only",
        action="store_true",
        help="Ignore unapplied migrations (check applied-only set)",
    )

    args = parser.parse_args()

    print("[*] Auditing flag-to-schema migration dependencies...")
    violations = []

    for item in MIGRATIONS:
        if args.flag and item["flag_name"] != args.flag:
            continue
        if args.applied_only and not item["applied"]:
            continue
        if item["required_for_enabled"] and not item["applied"]:
            violations.append(item)

    if violations:
        print(f"[!] BLOCKED: Found {len(violations)} unapplied schema migration(s) required by feature flags:", file=sys.stderr)
        for v in violations:
            print(f"    - Flag '{v['flag_name']}' requires unapplied migration '{v['migration_id']}'", file=sys.stderr)
        return 1

    print("[+] All required migrations are applied. Safe to proceed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
