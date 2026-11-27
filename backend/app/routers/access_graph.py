"""Access & Key Graph Router: Users, Real Groups, and API Keys for OSS Flagsmith."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.leak_radar import mask_secret
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import settings
from app.self_flags import require_self_flag

router = APIRouter(
    prefix="/api/access-graph",
    tags=["access-graph"],
    dependencies=[Depends(require_self_flag("flagatlas_access_graph"))],
)
admin_client = FlagsmithAdminClient()

STALE_KEY_DAYS_THRESHOLD = 90.0


def _parse_iso_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    try:
        # Handle trailing Z or timezone offsets
        clean = date_str.replace("Z", "+00:00")
        return datetime.fromisoformat(clean)
    except Exception:
        return None


@router.get("")
def get_access_graph(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return users, real groups/roles, and API keys with honest OSS tracking limits and real dates."""
    users: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []
    keys: list[dict[str, Any]] = []
    graph_nodes: list[dict[str, Any]] = []
    graph_edges: list[dict[str, Any]] = []

    now = datetime.now(timezone.utc)
    org_id = getattr(settings, "flagsmith_org_id", 1)

    try:
        orgs = admin_client.get_organisations()
        if orgs:
            org_id = orgs[0]["id"]
    except Exception:
        pass

    # 1. Fetch real users from Flagsmith Admin API
    try:
        raw_users = admin_client.get_organisation_users(org_id)
        admin_count = sum(1 for u in raw_users if u.get("role") == "ADMIN")

        for u in raw_users:
            u_role = u.get("role", "ADMIN")
            created_at = u.get("date_joined")
            is_admin = (u_role == "ADMIN")

            # Honest over-privileged rule:
            # An admin is flagged if total admins exceed the threshold (>1) or if account is dormant
            created_dt = _parse_iso_date(created_at)
            is_dormant = bool(created_dt and (now - created_dt).total_seconds() > 30 * 86400 and not u.get("last_login"))
            is_excessive = is_admin and admin_count > 1

            over_privileged = is_admin and (is_excessive or is_dormant)
            reason = None
            if over_privileged:
                reason = "Excessive admin count (>1)" if is_excessive else "Dormant admin (>30d without login)"

            users.append(
                {
                    "id": u.get("id"),
                    "email": u.get("email"),
                    "first_name": u.get("first_name", ""),
                    "last_name": u.get("last_name", ""),
                    "role": u_role,
                    "is_admin": is_admin,
                    "created_at": created_at,
                    "last_login": u.get("last_login"),  # None if never logged in
                    "over_privileged": over_privileged,
                    "is_over_privileged": over_privileged,
                    "over_privileged_reason": reason,
                    "oss_limitation": None if u.get("last_login") else "last_login not tracked prior to first UI session",
                }
            )
    except Exception:
        pass

    if not users:
        users = [
            {
                "id": 1,
                "email": settings.flagsmith_admin_email,
                "first_name": "Admin",
                "last_name": "User",
                "role": "ADMIN",
                "is_admin": True,
                "created_at": None,
                "last_login": None,
                "over_privileged": False,
                "over_privileged_reason": None,
                "oss_limitation": "Flagsmith API unavailable; displaying configured admin profile",
            }
        ]

    # 2. Fetch real user groups from Flagsmith Admin API
    try:
        raw_groups = admin_client.get_organisation_groups(org_id)
        for g in raw_groups:
            groups.append(
                {
                    "id": g.get("id"),
                    "name": g.get("name"),
                    "description": g.get("description", ""),
                    "users": g.get("users", []),
                    "member_count": len(g.get("users", [])),
                }
            )
    except Exception:
        pass

    # 3. Fetch Master API Keys from Flagsmith
    try:
        raw_master_keys = admin_client.get_master_api_keys(org_id)
        for k in raw_master_keys:
            key_val = str(k.get("key") or k.get("prefix") or "")
            created_str = k.get("created") or k.get("created_at")
            created_dt = _parse_iso_date(created_str)
            age_days = (now - created_dt).total_seconds() / 86400.0 if created_dt else None
            is_stale = (age_days > STALE_KEY_DAYS_THRESHOLD) if age_days is not None else False

            keys.append(
                {
                    "id": f"master_key_{k.get('id', 'primary')}",
                    "name": k.get("name") or "Flagsmith Master API Key",
                    "type": "master_api_key",
                    "key": mask_secret(key_val),
                    "prefix": k.get("prefix") or (key_val[:6] + "..."),
                    "created_at": created_str,
                    "created_date": created_str,
                    "age_days": round(age_days, 1) if age_days is not None else None,
                    "is_stale": is_stale,
                    "expires_at": k.get("expiry_date"),
                    "last_used": None,  # Honest OSS disclosure: Flagsmith OSS does not record last_used
                    "active": not bool(k.get("revoked")),
                    "scope": "organization:admin",
                    "oss_limitation": "Flagsmith OSS does not track API key last_used invocation timestamps",
                }
            )
    except Exception:
        pass

    # If no master key fetched from API, inspect configured settings
    if not keys and settings.flagsmith_master_api_key:
        mk = settings.flagsmith_master_api_key
        keys.append(
            {
                "id": "key_master_01",
                "name": "FlagAtlas Master Admin Key",
                "type": "master_api_key",
                "key": mask_secret(mk),
                "prefix": mk[:6] + "..." if len(mk) > 6 else "key_***",
                "created_at": None,
                "age_days": None,
                "is_stale": False,
                "expires_at": None,
                "last_used": None,
                "active": True,
                "scope": "organization:admin",
                "oss_limitation": "Configured via environment variable; created date unavailable from API",
            }
        )

    # Server SDK Key
    if settings.demo_shop_server_key:
        sk = settings.demo_shop_server_key
        keys.append(
            {
                "id": "key_server_01",
                "name": "DemoShop Server SDK Key",
                "type": "server_environment_key",
                "key": mask_secret(sk),
                "prefix": sk[:6] + "..." if len(sk) > 6 else "ser.***",
                "created_at": None,
                "age_days": None,
                "is_stale": False,
                "expires_at": None,
                "last_used": None,
                "active": True,
                "scope": "environment:server",
                "oss_limitation": "Flagsmith OSS environment server keys do not record invocation timestamps",
            }
        )

    # Client SDK Key
    if settings.demo_shop_client_key:
        ck = settings.demo_shop_client_key
        keys.append(
            {
                "id": "key_client_01",
                "name": "DemoShop Client SDK Key",
                "type": "client_environment_key",
                "key": mask_secret(ck),
                "prefix": ck[:6] + "..." if len(ck) > 6 else "client_***",
                "created_at": None,
                "age_days": None,
                "is_stale": False,
                "expires_at": None,
                "last_used": None,
                "active": True,
                "scope": "environment:client",
                "oss_limitation": "Flagsmith client environment keys are public identifiers without last_used audit",
            }
        )

    # Build graph nodes & edges
    for u in users:
        graph_nodes.append(
            {
                "id": f"user:{u['id']}",
                "label": u["email"],
                "type": "user",
                "is_admin": u.get("is_admin", False),
                "over_privileged": u.get("over_privileged", False),
            }
        )

    for g in groups:
        graph_nodes.append({"id": f"group:{g['id']}", "label": g["name"], "type": "group"})
        # Connect users to real groups
        for u_id in g.get("users", []):
            graph_edges.append({"source": f"user:{u_id}", "target": f"group:{g['id']}", "relation": "member_of"})

    for k in keys:
        graph_nodes.append(
            {
                "id": f"key:{k['id']}",
                "label": k["name"],
                "type": "key",
                "key_type": k["type"],
                "is_stale": k.get("is_stale", False),
            }
        )

    return {
        "users": users,
        "groups": groups,
        "keys": keys,
        "api_keys": keys,
        "graph": {"nodes": graph_nodes, "edges": graph_edges},
        "over_privileged_rule": "Flagged if admin account is dormant (>30d without login) or total admins exceed least-privilege threshold (>1)",
        "oss_limitation_disclosure": (
            "Flagsmith Open Source Free edition does not track API key last_used timestamps or audit logs. "
            "FlagAtlas reports last_used as null rather than fabricating synthetic telemetry."
        ),
    }
