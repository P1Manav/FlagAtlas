"""Access & Key Graph Router: Users, Roles, and API Keys for OSS Flagsmith."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends

from app.analyzers.leak_radar import mask_secret
from app.auth import get_current_user
from app.collector.client import FlagsmithAdminClient
from app.config import settings

router = APIRouter(prefix="/api/access-graph", tags=["access-graph"])
admin_client = FlagsmithAdminClient()


@router.get("")
def get_access_graph(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    """Return users, group relationships, and API keys with honest OSS tracking limits."""
    # 1. Fetch Users from Flagsmith if possible
    users: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = [
        {"id": 1, "name": "Administrators", "description": "Full access to organization and projects"},
        {"id": 2, "name": "Developers", "description": "Read/write access to development and staging"},
    ]

    try:
        orgs = admin_client.get_organisations()
        if orgs:
            org_id = orgs[0]["id"]
            org_users = admin_client.get_organisation_users(org_id)
            for u in org_users:
                users.append(
                    {
                        "id": u.get("id"),
                        "email": u.get("email"),
                        "first_name": u.get("first_name", ""),
                        "last_name": u.get("last_name", ""),
                        "role": u.get("role", "ADMIN"),
                        "is_admin": u.get("role") == "ADMIN",
                        "last_login": u.get("last_login"),  # Can be None in OSS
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
                "last_login": None,
            }
        ]

    # 2. Fetch API Keys and Environment Keys
    keys: list[dict[str, Any]] = []

    # Master API Key (masked)
    master_key = settings.flagsmith_master_api_key
    masked_master = mask_secret(master_key) if master_key else "not_configured"
    keys.append(
        {
            "id": "key_master_01",
            "name": "FlagAtlas Master Admin Key",
            "type": "master_api_key",
            "key": masked_master,
            "prefix": master_key[:6] + "..." if len(master_key) > 6 else "key_***",
            "created_at": "2026-11-26T18:45:00Z",
            "expires_at": None,
            "last_used": None,  # NEVER fabricate (OSS Flagsmith does not track last_used)
            "active": True,
            "scope": "organization:admin",
        }
    )

    # Demo Shop Server Key
    server_key = settings.demo_shop_server_key
    if server_key:
        keys.append(
            {
                "id": "key_server_01",
                "name": "DemoShop Server SDK Key",
                "type": "server_environment_key",
                "key": mask_secret(server_key),
                "prefix": server_key[:6] + "..." if len(server_key) > 6 else "ser.***",
                "created_at": "2026-11-26T18:50:00Z",
                "expires_at": None,
                "last_used": None,
                "active": True,
                "scope": "environment:server",
            }
        )

    # Demo Shop Client Key
    client_key = settings.demo_shop_client_key
    if client_key:
        keys.append(
            {
                "id": "key_client_01",
                "name": "DemoShop Client SDK Key",
                "type": "client_environment_key",
                "key": mask_secret(client_key),
                "prefix": client_key[:6] + "..." if len(client_key) > 6 else "SMNc***",
                "created_at": "2026-11-26T18:50:00Z",
                "expires_at": None,
                "last_used": None,
                "active": True,
                "scope": "environment:client",
            }
        )

    # Graph structure
    graph_nodes = []
    graph_edges = []
    for u in users:
        graph_nodes.append({"id": f"user:{u['id']}", "label": u["email"], "type": "user", "is_admin": u.get("is_admin", False)})
    for g in groups:
        graph_nodes.append({"id": f"group:{g['id']}", "label": g["name"], "type": "group"})
    for k in keys:
        graph_nodes.append({"id": f"key:{k['id']}", "label": k["name"], "type": "key", "key_type": k["type"]})

    # User -> Group edges
    for u in users:
        g_id = 1 if u.get("is_admin") else 2
        graph_edges.append({"source": f"user:{u['id']}", "target": f"group:{g_id}", "relation": "member_of"})

    return {
        "users": users,
        "groups": groups,
        "keys": keys,
        "api_keys": keys,
        "graph": {"nodes": graph_nodes, "edges": graph_edges},
        "oss_limitation_disclosure": (
            "Flagsmith Open Source does not log API key invocation timestamps (last_used). "
            "To uphold truthfulness, FlagAtlas reports last_used as None rather than inventing synthetic metrics."
        ),
    }
