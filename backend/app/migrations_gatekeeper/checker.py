"""Migration Gatekeeper: Tracks flag-to-schema-migration dependencies."""

from __future__ import annotations

from typing import Any

MIGRATION_RULES = [
    {
        "flag_name": "order_ledger_v2_migration",
        "migration_id": "0002_order_ledger_v2",
        "description": "PostgreSQL partitioned order ledger schema v2",
        "applied": True,  # Seeded as applied in demo
        "required_for_enabled": True,
    },
    {
        "flag_name": "unapplied_db_schema_gate",
        "migration_id": "0003_future_unapplied_table",
        "description": "Simulated pending unapplied schema change",
        "applied": False,  # Pending / unapplied
        "required_for_enabled": True,
    },
]


def get_migration_statuses() -> list[dict[str, Any]]:
    """Return all flag-to-migration dependencies."""
    return list(MIGRATION_RULES)


def is_flag_migration_safe(flag_name: str, desired_enabled: bool) -> tuple[bool, str]:
    """Check if a flag can safely be enabled without schema mismatch."""
    if not desired_enabled:
        return True, "Disabling flags is always migration-safe."

    for rule in MIGRATION_RULES:
        if rule["flag_name"] == flag_name and rule["required_for_enabled"]:
            if not rule["applied"]:
                return (
                    False,
                    f"Blocked by Migration Gatekeeper: Flag '{flag_name}' requires unapplied database migration '{rule['migration_id']}'",
                )
    return True, "All required migrations are applied."
