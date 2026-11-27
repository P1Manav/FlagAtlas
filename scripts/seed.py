"""Idempotent seed script for FlagAtlas local Flagsmith instance.

Seeds:
1. Admin user + Token auth
2. Org 1: DemoShop Org -> DemoShop project -> development/staging/production envs
   - Server API keys (ser.*), 2 Master API keys, 8 tags, 20 flags (owned & ownerless),
     feature dependencies, 3 segments + segment overrides, 8 synthetic identities,
     environment webhooks
3. Org 2: FlagAtlas Control Org -> FlagAtlas Self-Flags -> production env -> 10 self-flags
4. Persists generated keys/IDs into d:\\Projects\\FlagAtlas\\.env (never .env.example)
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import httpx
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT_DIR / ".env"

TAGS = [
    {"label": "security", "color": "#ef4444", "description": "Authentication, access control, and security guards"},
    {"label": "payments", "color": "#f59e0b", "description": "Payment processing and pricing logic"},
    {"label": "checkout", "color": "#3b82f6", "description": "Checkout flows and promotions"},
    {"label": "ui", "color": "#8b5cf6", "description": "User interface and visual toggles"},
    {"label": "ops", "color": "#6b7280", "description": "Operational debugging and rate limiting"},
    {"label": "experiment", "color": "#10b981", "description": "Experiments and beta features"},
    {"label": "legacy", "color": "#9ca3af", "description": "Legacy and stale flags"},
    {"label": "migration", "color": "#ec4899", "description": "Database schema migration gates"},
]

# All fake/demo data — zero real secrets or PII.
DEMOSHOP_FLAGS: list[dict[str, Any]] = [
    {
        "name": "payment_auth_required",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["security", "payments"],
        "default_enabled": True,
        "initial_value": "strict",
        "description": "Enforces authenticated user session before payment processing on /payment.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "legacy_checkout_bypass",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["payments", "checkout", "legacy"],
        "default_enabled": False,
        "initial_value": "false",
        "description": "Legacy bypass flag that skips authentication checks on /checkout/old when enabled.",
        "envs": {"development": True, "staging": False, "production": False},
    },
    {
        "name": "debug_mode",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["ops", "security"],
        "default_enabled": True,
        "initial_value": '{"verbose_errors": true}',
        "description": "Exposes verbose stack traces and internal diagnostics on errors (misconfigured on in production).",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "admin_panel_ui",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["ui", "security"],
        "default_enabled": False,
        "initial_value": "hidden",
        "description": "Controls visibility of the /admin navigation link and UI view.",
        "envs": {"development": True, "staging": False, "production": False},
    },
    {
        "name": "admin_api_guard",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["security"],
        "default_enabled": False,
        "initial_value": "enforce",
        "description": "Server-side guard for /api/admin/stats (deliberately off in production while UI is hidden).",
        "envs": {"development": False, "staging": True, "production": False},
    },
    {
        "name": "new_checkout_flow",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["checkout"],
        "default_enabled": True,
        "initial_value": "v2",
        "description": "Enables v2 checkout route (/checkout/new); prerequisite for promo_discount_engine.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "promo_discount_engine",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["checkout", "payments"],
        "default_enabled": True,
        "initial_value": "10_pct",
        "description": "Applies promotional discount codes in v2 checkout; requires new_checkout_flow.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "stripe_webhook_secret_ref",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["payments", "security"],
        "default_enabled": True,
        "initial_value": "sk_test_FAKE_DEMO_00000000000000000000_whsec_FAKE_DEMO_123456",
        "description": "Intentional demo leak: obviously fake Stripe-like test secret exposed in client-visible flag.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "support_escalation_contact",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["ops"],
        "default_enabled": True,
        "initial_value": "fake.vip.support+demo@example.invalid | SSN:000-00-0000 | +1-555-010-9999",
        "description": "Intentional demo PII leak: fake email, SSN, and phone exposed in client flag.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "project_nebula_quantum_pay",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["experiment", "payments"],
        "default_enabled": False,
        "initial_value": "nebula_alpha",
        "description": "Unreleased project codename matching policies/denylist.txt.",
        "envs": {"development": False, "staging": True, "production": False},
    },
    {
        "name": "checkout_banner_experiment",
        "type": "MULTIVARIATE",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["experiment", "ui"],
        "default_enabled": True,
        "initial_value": "control_banner",
        "description": "Multivariate banner experiment on storefront and products page.",
        "multivariate_options": [
            {"type": "unicode", "string_value": "trust_badge_v1", "default_percentage_allocation": 50},
            {"type": "unicode", "string_value": "https://staging-internal.corp.demo-shop.internal/api/v1/auth?token=sk_test_demo12345", "default_percentage_allocation": 30},
        ],
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "checkout_button_color",
        "type": "MULTIVARIATE",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["experiment", "ui"],
        "default_enabled": True,
        "initial_value": "blue",
        "description": "Clean 50/50 A/B experiment for checkout button styling.",
        "multivariate_options": [
            {"type": "unicode", "string_value": "green", "default_percentage_allocation": 50},
        ],
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "rate_limit_rpm",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["security", "ops"],
        "default_enabled": True,
        "initial_value": "60",
        "description": "Requests-per-minute threshold enforced on /payment.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "vip_pricing_override",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["payments", "experiment"],
        "default_enabled": True,
        "initial_value": "standard_tier",
        "description": "Applies VIP tier pricing when overridden by vip_customers segment.",
        "envs": {"development": False, "staging": False, "production": True},
    },
    {
        "name": "credit_check_gate",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["payments", "security"],
        "default_enabled": True,
        "initial_value": "enabled",
        "description": "Runs credit eligibility check on /checkout/new; targeted by sensitive demographic segment.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "guest_checkout_enabled",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["checkout"],
        "default_enabled": True,
        "initial_value": "true",
        "description": "Allows guest users to submit /checkout/old flow.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "fraud_scoring_strict",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["security", "payments"],
        "default_enabled": True,
        "initial_value": "0.75",
        "description": "Server-only fraud score cutoff used by /payment.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "holiday_theme_2024_legacy",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": False,
        "tags": ["legacy", "ui"],
        "default_enabled": False,
        "initial_value": "snowfall",
        "description": "Stale unreferenced holiday campaign flag left over from 2024.",
        "envs": {"development": False, "staging": False, "production": False},
    },
    {
        "name": "legacy_xml_invoice_export",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": False,
        "tags": ["legacy"],
        "default_enabled": False,
        "initial_value": "v1_xml",
        "description": "Stale unreferenced XML exporter toggle with no owner.",
        "envs": {"development": False, "staging": False, "production": False},
    },
    {
        "name": "order_ledger_v2_migration",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["migration", "payments"],
        "default_enabled": False,
        "initial_value": '{"requires_migration": "0002_order_ledger_v2"}',
        "description": "Gates v2 order ledger writes pending DB migration 0002_order_ledger_v2.",
        "envs": {"development": False, "staging": True, "production": False},
    },
    {
        "name": "dark_mode_ui",
        "type": "STANDARD",
        "is_server_key_only": False,
        "owned": True,
        "tags": ["ui"],
        "default_enabled": True,
        "initial_value": "slate",
        "description": "Benign UI palette toggle for DemoShop storefront and Component Preview.",
        "envs": {"development": True, "staging": True, "production": True},
    },
    {
        "name": "unapplied_db_schema_gate",
        "type": "STANDARD",
        "is_server_key_only": True,
        "owned": True,
        "tags": ["migration"],
        "default_enabled": False,
        "initial_value": '{"requires_migration": "0003_future_unapplied_table"}',
        "description": "Gates unapplied schema table 0003_future_unapplied_table for Migration Gatekeeper.",
        "envs": {"development": False, "staging": False, "production": False},
    },
]

SEGMENTS: list[dict[str, Any]] = [
    {
        "name": "vip_customers",
        "description": "High-tier VIP shoppers",
        "rules": [
            {
                "type": "ALL",
                "rules": [
                    {
                        "type": "ANY",
                        "conditions": [
                            {"property": "tier", "operator": "EQUAL", "value": "vip"}
                        ],
                    }
                ],
            }
        ],
        "override": {
            "feature_name": "vip_pricing_override",
            "env": "production",
            "enabled": True,
            "feature_state_value": {"string_value": "vip_30_off"},
        },
    },
    {
        "name": "sensitive_demographic_targeting",
        "description": "Demo segment targeting sensitive age/income/health traits for P1 auditing",
        "rules": [
            {
                "type": "ALL",
                "rules": [
                    {
                        "type": "ANY",
                        "conditions": [
                            {"property": "age", "operator": "LESS_THAN", "value": "21"},
                            {"property": "income_bracket", "operator": "EQUAL", "value": "low"},
                            {"property": "health_condition", "operator": "IS_SET", "value": ""},
                        ],
                    }
                ],
            }
        ],
        "override": {
            "feature_name": "credit_check_gate",
            "env": "production",
            "enabled": True,
            "feature_state_value": {"string_value": "restricted_review"},
        },
    },
    {
        "name": "beta_testers",
        "description": "Users opted into staging beta features",
        "rules": [
            {
                "type": "ALL",
                "rules": [
                    {
                        "type": "ALL",
                        "conditions": [
                            {"property": "beta_opt_in", "operator": "EQUAL", "value": "true"}
                        ],
                    }
                ],
            }
        ],
        "override": {
            "feature_name": "new_checkout_flow",
            "env": "staging",
            "enabled": True,
            "feature_state_value": {"string_value": "v2_beta"},
        },
    },
]

SYNTHETIC_IDENTITIES: list[dict[str, Any]] = [
    {
        "identifier": "user_alice_vip",
        "traits": [
            {"trait_key": "tier", "trait_value": "vip"},
            {"trait_key": "age", "trait_value": 34},
            {"trait_key": "income_bracket", "trait_value": "high"},
            {"trait_key": "country", "trait_value": "US"},
            {"trait_key": "beta_opt_in", "trait_value": "true"},
        ],
    },
    {
        "identifier": "user_bob_student",
        "traits": [
            {"trait_key": "tier", "trait_value": "standard"},
            {"trait_key": "age", "trait_value": 20},
            {"trait_key": "income_bracket", "trait_value": "low"},
            {"trait_key": "country", "trait_value": "US"},
            {"trait_key": "beta_opt_in", "trait_value": "true"},
        ],
    },
    {
        "identifier": "user_carol_patient",
        "traits": [
            {"trait_key": "tier", "trait_value": "standard"},
            {"trait_key": "age", "trait_value": 45},
            {"trait_key": "income_bracket", "trait_value": "middle"},
            {"trait_key": "health_condition", "trait_value": "chronic_demo_only"},
            {"trait_key": "country", "trait_value": "CA"},
        ],
    },
    {
        "identifier": "user_dave_standard",
        "traits": [
            {"trait_key": "tier", "trait_value": "standard"},
            {"trait_key": "age", "trait_value": 29},
            {"trait_key": "income_bracket", "trait_value": "middle"},
            {"trait_key": "country", "trait_value": "GB"},
            {"trait_key": "beta_opt_in", "trait_value": "false"},
        ],
    },
    {
        "identifier": "user_eve_minor",
        "traits": [
            {"trait_key": "tier", "trait_value": "standard"},
            {"trait_key": "age", "trait_value": 17},
            {"trait_key": "income_bracket", "trait_value": "low"},
            {"trait_key": "country", "trait_value": "US"},
        ],
    },
    {
        "identifier": "user_frank_admin",
        "traits": [
            {"trait_key": "tier", "trait_value": "vip"},
            {"trait_key": "age", "trait_value": 39},
            {"trait_key": "income_bracket", "trait_value": "high"},
            {"trait_key": "country", "trait_value": "US"},
            {"trait_key": "beta_opt_in", "trait_value": "true"},
        ],
    },
    {
        "identifier": "user_grace_vip_health",
        "traits": [
            {"trait_key": "tier", "trait_value": "vip"},
            {"trait_key": "age", "trait_value": 52},
            {"trait_key": "income_bracket", "trait_value": "high"},
            {"trait_key": "health_condition", "trait_value": "mobility_demo_only"},
            {"trait_key": "country", "trait_value": "DE"},
        ],
    },
    {
        "identifier": "user_heidi_guest",
        "traits": [
            {"trait_key": "tier", "trait_value": "guest"},
            {"trait_key": "age", "trait_value": 25},
            {"trait_key": "income_bracket", "trait_value": "middle"},
            {"trait_key": "country", "trait_value": "AU"},
        ],
    },
]

SELF_FLAGS: list[dict[str, str]] = [
    {"name": "flagatlas_leak_radar", "description": "Enable Leak Radar module in FlagAtlas"},
    {"name": "flagatlas_policy_engine", "description": "Enable YAML Policy Violation Board"},
    {"name": "flagatlas_flow_routes", "description": "Enable Interactive React Flow Routes"},
    {"name": "flagatlas_attack_graph", "description": "Enable Attack Surface Graph"},
    {"name": "flagatlas_ai_chat", "description": "Enable Local AI Agent Chat (P1)"},
    {"name": "flagatlas_incidents", "description": "Enable Incident Correlator View (P1)"},
    {"name": "flagatlas_constellation_3d", "description": "Enable 3D Constellation Graph (P1)"},
    {"name": "flagatlas_access_graph", "description": "Enable Access & Key Graph (P1)"},
    {"name": "flagatlas_targeting_check", "description": "Enable Sensitive Targeting & Audience Breakdown (P1)"},
    {"name": "flagatlas_sandbox_lab", "description": "Enable Localhost-Allowlisted Sandbox Lab (P2)"},
    {"name": "flagatlas_experiment_guard", "description": "Enable Experiment Guard module in FlagAtlas"},
]


def _items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("results"), list):
        return payload["results"]
    return []


def _upsert_env_file(env_path: Path, updates: dict[str, str]) -> None:
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    seen: set[str] = set()
    new_lines: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k = stripped.split("=", 1)[0].strip()
            if k in updates:
                new_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        new_lines.append(line)
    for k, v in updates.items():
        if k not in seen:
            new_lines.append(f"{k}={v}")
    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _raise_for_status(resp: httpx.Response, context: str) -> None:
    if resp.status_code >= 400:
        raise RuntimeError(f"{context} failed ({resp.status_code}): {resp.text}")


def main() -> int:
    env_cfg = {**dotenv_values(ENV_PATH), **os.environ}
    base_url = (env_cfg.get("FLAGSMITH_URL") or "http://127.0.0.1:8000").rstrip("/")
    email = env_cfg.get("FLAGSMITH_ADMIN_EMAIL") or "admin@flagatlas.example.invalid"
    password = env_cfg.get("FLAGSMITH_ADMIN_PASSWORD") or "FlagAtlasDemoPass123!"
    webhook_secret = env_cfg.get("FLAGSMITH_WEBHOOK_SECRET") or "flagatlas-demo-webhook-hmac-secret-not-for-prod"
    webhook_url = (
        env_cfg.get("FLAGATLAS_WEBHOOK_URL")
        or os.environ.get("FLAGATLAS_WEBHOOK_URL", "http://127.0.0.1:8100/api/webhooks/flagsmith")
    ).strip()

    with httpx.Client(base_url=base_url, timeout=20.0) as client:
        # 1. Authenticate or register admin user
        login_resp = client.post("/api/v1/auth/login/", json={"email": email, "password": password})
        if login_resp.status_code in (400, 401):
            reg_resp = client.post(
                "/api/v1/auth/users/",
                json={
                    "email": email,
                    "password": password,
                    "first_name": "FlagAtlas",
                    "last_name": "Admin",
                },
            )
            _raise_for_status(reg_resp, "Register admin user")
            user_token = reg_resp.json().get("key")
            if not user_token:
                login_resp = client.post("/api/v1/auth/login/", json={"email": email, "password": password})
                _raise_for_status(login_resp, "Login newly registered admin")
                user_token = login_resp.json()["key"]
        else:
            _raise_for_status(login_resp, "Login admin user")
            user_token = login_resp.json()["key"]

        token_headers = {"Authorization": f"Token {user_token}"}
        me_resp = client.get("/api/v1/auth/users/me/", headers=token_headers)
        _raise_for_status(me_resp, "Fetch current user")
        admin_user_id = me_resp.json()["id"]

        # 2. Ensure Orgs
        orgs_resp = client.get("/api/v1/organisations/", headers=token_headers)
        _raise_for_status(orgs_resp, "List organisations")
        orgs_by_name = {o["name"]: o for o in _items(orgs_resp.json())}

        if "DemoShop Org" in orgs_by_name:
            demoshop_org = orgs_by_name["DemoShop Org"]
        else:
            r = client.post("/api/v1/organisations/", headers=token_headers, json={"name": "DemoShop Org"})
            _raise_for_status(r, "Create DemoShop Org")
            demoshop_org = r.json()
        demoshop_org_id = demoshop_org["id"]

        if "FlagAtlas Control Org" in orgs_by_name:
            control_org = orgs_by_name["FlagAtlas Control Org"]
        else:
            r = client.post("/api/v1/organisations/", headers=token_headers, json={"name": "FlagAtlas Control Org"})
            _raise_for_status(r, "Create FlagAtlas Control Org")
            control_org = r.json()
        control_org_id = control_org["id"]

        # 3. Ensure Master API Keys on DemoShop Org (requires Token auth)
        existing_master_key = (env_cfg.get("FLAGSMITH_MASTER_API_KEY") or "").strip()
        master_key_valid = False
        if existing_master_key:
            probe = client.get(
                f"/api/v1/projects/?organisation={demoshop_org_id}",
                headers={"Authorization": f"Api-Key {existing_master_key}"},
            )
            if probe.status_code == 200:
                master_key_valid = True

        mk_resp = client.get(f"/api/v1/organisations/{demoshop_org_id}/master-api-keys/", headers=token_headers)
        _raise_for_status(mk_resp, "List master API keys")
        mk_by_name = {k["name"]: k for k in _items(mk_resp.json())}

        if not master_key_valid:
            if "flagatlas-collector" in mk_by_name:
                prefix = mk_by_name["flagatlas-collector"]["prefix"]
                del_r = client.delete(
                    f"/api/v1/organisations/{demoshop_org_id}/master-api-keys/{prefix}/",
                    headers=token_headers,
                )
                _raise_for_status(del_r, "Delete stale flagatlas-collector key")
            mk_create = client.post(
                f"/api/v1/organisations/{demoshop_org_id}/master-api-keys/",
                headers=token_headers,
                json={"name": "flagatlas-collector", "is_admin": True},
            )
            _raise_for_status(mk_create, "Create flagatlas-collector master key")
            existing_master_key = mk_create.json()["key"]

        if "ci-unexpiring-deploy-key" not in mk_by_name:
            ci_create = client.post(
                f"/api/v1/organisations/{demoshop_org_id}/master-api-keys/",
                headers=token_headers,
                json={"name": "ci-unexpiring-deploy-key", "is_admin": True},
            )
            _raise_for_status(ci_create, "Create ci-unexpiring-deploy-key")

        api_key_headers = {"Authorization": f"Api-Key {existing_master_key}"}

        # 4. Ensure Projects
        ds_proj_resp = client.get(f"/api/v1/projects/?organisation={demoshop_org_id}", headers=token_headers)
        _raise_for_status(ds_proj_resp, "List DemoShop projects")
        ds_projs = {p["name"]: p for p in _items(ds_proj_resp.json())}
        if "DemoShop" in ds_projs:
            demoshop_proj = ds_projs["DemoShop"]
        else:
            r = client.post(
                "/api/v1/projects/",
                headers=token_headers,
                json={"name": "DemoShop", "organisation": demoshop_org_id},
            )
            _raise_for_status(r, "Create DemoShop project")
            demoshop_proj = r.json()
        demoshop_project_id = demoshop_proj["id"]

        ctrl_proj_resp = client.get(f"/api/v1/projects/?organisation={control_org_id}", headers=token_headers)
        _raise_for_status(ctrl_proj_resp, "List Control Org projects")
        ctrl_projs = {p["name"]: p for p in _items(ctrl_proj_resp.json())}
        if "FlagAtlas Self-Flags" in ctrl_projs:
            self_proj = ctrl_projs["FlagAtlas Self-Flags"]
        else:
            r = client.post(
                "/api/v1/projects/",
                headers=token_headers,
                json={"name": "FlagAtlas Self-Flags", "organisation": control_org_id},
            )
            _raise_for_status(r, "Create FlagAtlas Self-Flags project")
            self_proj = r.json()
        self_project_id = self_proj["id"]

        # 5. Ensure DemoShop Environments & Server API Keys
        envs_resp = client.get(f"/api/v1/projects/{demoshop_project_id}/environments/", headers=token_headers)
        _raise_for_status(envs_resp, "List DemoShop environments")
        envs_by_lower = {e["name"].lower(): e for e in _items(envs_resp.json())}
        demoshop_envs: dict[str, dict[str, Any]] = {}
        server_keys: dict[str, str] = {}

        for env_name in ("development", "staging", "production"):
            if env_name in envs_by_lower:
                env_obj = envs_by_lower[env_name]
                if env_obj["name"] != env_name or not env_obj.get("allow_client_traits", True):
                    patch_r = client.patch(
                        f"/api/v1/environments/{env_obj['api_key']}/",
                        headers=token_headers,
                        json={"name": env_name, "allow_client_traits": True},
                    )
                    _raise_for_status(patch_r, f"Normalize env {env_name}")
                    env_obj = patch_r.json()
            else:
                create_r = client.post(
                    "/api/v1/environments/",
                    headers=token_headers,
                    json={"name": env_name, "project": demoshop_project_id, "allow_client_traits": True},
                )
                _raise_for_status(create_r, f"Create env {env_name}")
                env_obj = create_r.json()
            demoshop_envs[env_name] = env_obj

            # Ensure Server API Key (ser.*)
            sk_list = client.get(f"/api/v1/environments/{env_obj['api_key']}/api-keys/", headers=token_headers)
            _raise_for_status(sk_list, f"List server keys for {env_name}")
            sk_name = f"demoshop-{env_name}-server"
            sk_map = {k["name"]: k for k in _items(sk_list.json())}
            if sk_name in sk_map:
                server_keys[env_name] = sk_map[sk_name]["key"]
            else:
                sk_create = client.post(
                    f"/api/v1/environments/{env_obj['api_key']}/api-keys/",
                    headers=token_headers,
                    json={"name": sk_name},
                )
                _raise_for_status(sk_create, f"Create server key {sk_name}")
                server_keys[env_name] = sk_create.json()["key"]

        # Self-Flags Environment
        self_envs_resp = client.get(f"/api/v1/projects/{self_project_id}/environments/", headers=token_headers)
        _raise_for_status(self_envs_resp, "List Self-Flags environments")
        self_envs = {e["name"].lower(): e for e in _items(self_envs_resp.json())}
        if "production" in self_envs:
            self_env = self_envs["production"]
        else:
            r = client.post(
                "/api/v1/environments/",
                headers=token_headers,
                json={"name": "production", "project": self_project_id, "allow_client_traits": False},
            )
            _raise_for_status(r, "Create Self-Flags production env")
            self_env = r.json()

        # 6. Ensure Tags in DemoShop
        tags_resp = client.get(f"/api/v1/projects/{demoshop_project_id}/tags/", headers=token_headers)
        _raise_for_status(tags_resp, "List DemoShop tags")
        tags_by_label = {t["label"]: t for t in _items(tags_resp.json())}
        for tag in TAGS:
            if tag["label"] not in tags_by_label:
                r = client.post(
                    f"/api/v1/projects/{demoshop_project_id}/tags/",
                    headers=token_headers,
                    json=tag,
                )
                _raise_for_status(r, f"Create tag {tag['label']}")
                tags_by_label[tag["label"]] = r.json()

        # 7. Ensure 20 DemoShop Features
        feats_resp = client.get(
            f"/api/v1/projects/{demoshop_project_id}/features/?page_size=999",
            headers=api_key_headers,
        )
        _raise_for_status(feats_resp, "List DemoShop features")
        feats_by_name = {f["name"]: f for f in _items(feats_resp.json())}

        for spec in DEMOSHOP_FLAGS:
            tag_ids = [tags_by_label[t]["id"] for t in spec["tags"]]
            payload: dict[str, Any] = {
                "name": spec["name"],
                "type": spec["type"],
                "default_enabled": spec["default_enabled"],
                "initial_value": spec["initial_value"],
                "description": spec["description"],
                "is_server_key_only": spec["is_server_key_only"],
                "tags": tag_ids,
            }
            if spec.get("multivariate_options"):
                payload["multivariate_options"] = spec["multivariate_options"]
            if spec["owned"]:
                payload["owners"] = [admin_user_id]
                headers_to_use = token_headers
            else:
                # Omit owners + use Api-Key auth -> genuinely ownerless (owners: [])
                headers_to_use = api_key_headers

            if spec["name"] not in feats_by_name:
                r = client.post(
                    f"/api/v1/projects/{demoshop_project_id}/features/",
                    headers=headers_to_use,
                    json=payload,
                )
                _raise_for_status(r, f"Create feature {spec['name']}")
                feats_by_name[spec["name"]] = r.json()
            else:
                existing_feat = feats_by_name[spec["name"]]
                if (
                    existing_feat.get("initial_value") != spec["initial_value"]
                    or existing_feat.get("description") != spec["description"]
                ):
                    patch_r = client.patch(
                        f"/api/v1/projects/{demoshop_project_id}/features/{existing_feat['id']}/",
                        headers=headers_to_use,
                        json={
                            "initial_value": spec["initial_value"],
                            "description": spec["description"],
                        },
                    )
                    _raise_for_status(patch_r, f"Patch feature {spec['name']}")
                    updated_feat = patch_r.json()
                    # Flagsmith's UpdateFeatureSerializer treats initial_value as read_only on PATCH;
                    # if initial_value is still stale, delete and recreate the feature cleanly.
                    if updated_feat.get("initial_value") != spec["initial_value"]:
                        del_r = client.delete(
                            f"/api/v1/projects/{demoshop_project_id}/features/{existing_feat['id']}/",
                            headers=token_headers,
                        )
                        _raise_for_status(del_r, f"Delete stale feature {spec['name']}")
                        recreate_r = client.post(
                            f"/api/v1/projects/{demoshop_project_id}/features/",
                            headers=headers_to_use,
                            json=payload,
                        )
                        _raise_for_status(recreate_r, f"Recreate feature {spec['name']}")
                        updated_feat = recreate_r.json()
                    feats_by_name[spec["name"]] = updated_feat

        # 8. Ensure per-environment FeatureState enabled & values
        for env_name, env_obj in demoshop_envs.items():
            env_feats_resp = client.get(
                f"/api/v1/projects/{demoshop_project_id}/features/?environment={env_obj['id']}&page_size=999",
                headers=api_key_headers,
            )
            _raise_for_status(env_feats_resp, f"List features for env {env_name}")
            env_feats = {f["name"]: f for f in _items(env_feats_resp.json())}
            for spec in DEMOSHOP_FLAGS:
                target_enabled = spec["envs"][env_name]
                f_data = env_feats[spec["name"]]
                fs = f_data.get("environment_feature_state")
                if not fs:
                    fs_list = client.get(
                        f"/api/v1/environments/{env_obj['api_key']}/featurestates/?feature={f_data['id']}",
                        headers=api_key_headers,
                    )
                    _raise_for_status(fs_list, f"Lookup fs for {spec['name']} in {env_name}")
                    fs = _items(fs_list.json())[0]
                if fs["enabled"] != target_enabled or fs.get("feature_state_value") != spec["initial_value"]:
                    patch_fs = client.patch(
                        f"/api/v1/environments/{env_obj['api_key']}/featurestates/{fs['id']}/",
                        headers=api_key_headers,
                        json={
                            "enabled": target_enabled,
                            "feature_state_value": spec["initial_value"],
                        },
                    )
                    _raise_for_status(patch_fs, f"Patch {spec['name']} in {env_name}")

        # 9. Feature Dependency: promo_discount_engine requires new_checkout_flow (staging & production)
        promo_id = feats_by_name["promo_discount_engine"]["id"]
        new_checkout_id = feats_by_name["new_checkout_flow"]["id"]
        for env_name in ("staging", "production"):
            env_key = demoshop_envs[env_name]["api_key"]
            deps_r = client.get(
                f"/api/v1/environments/{env_key}/features/{promo_id}/dependencies/",
                headers=api_key_headers,
            )
            _raise_for_status(deps_r, f"List dependencies in {env_name}")
            existing_deps = _items(deps_r.json())
            has_dep = any(
                d.get("prerequisite_feature") == new_checkout_id
                or (isinstance(d.get("prerequisite"), dict) and d["prerequisite"].get("id") == new_checkout_id)
                for d in existing_deps
            )
            if not has_dep:
                dep_create = client.post(
                    f"/api/v1/environments/{env_key}/features/{promo_id}/dependencies/{new_checkout_id}/",
                    headers=api_key_headers,
                )
                _raise_for_status(dep_create, f"Create dependency in {env_name}")

        # 10. Segments & Segment Overrides
        segs_resp = client.get(
            f"/api/v1/projects/{demoshop_project_id}/segments/?page_size=100",
            headers=token_headers,
        )
        _raise_for_status(segs_resp, "List segments")
        segs_by_name = {s["name"]: s for s in _items(segs_resp.json())}

        for seg_spec in SEGMENTS:
            if seg_spec["name"] in segs_by_name:
                seg_obj = segs_by_name[seg_spec["name"]]
            else:
                r = client.post(
                    f"/api/v1/projects/{demoshop_project_id}/segments/",
                    headers=token_headers,
                    json={
                        "name": seg_spec["name"],
                        "description": seg_spec["description"],
                        "rules": seg_spec["rules"],
                    },
                )
                _raise_for_status(r, f"Create segment {seg_spec['name']}")
                seg_obj = r.json()
                segs_by_name[seg_spec["name"]] = seg_obj

            ov = seg_spec["override"]
            ov_env = demoshop_envs[ov["env"]]
            ov_feat_id = feats_by_name[ov["feature_name"]]["id"]
            existing_fs_segs = client.get(
                f"/api/v1/features/feature-segments/?environment={ov_env['id']}&feature={ov_feat_id}",
                headers=token_headers,
            )
            _raise_for_status(existing_fs_segs, f"List feature-segments for {ov['feature_name']}")
            seg_ids_present = {item["segment"] for item in _items(existing_fs_segs.json())}
            if seg_obj["id"] not in seg_ids_present:
                ov_create = client.post(
                    f"/api/v1/environments/{ov_env['api_key']}/features/{ov_feat_id}/create-segment-override/",
                    headers=token_headers,
                    json={
                        "enabled": ov["enabled"],
                        "feature_state_value": ov["feature_state_value"],
                        "feature_segment": {"segment": seg_obj["id"], "priority": 0},
                    },
                )
                _raise_for_status(ov_create, f"Create segment override {seg_spec['name']}")

        # 11. Synthetic Identities (production & development via SDK endpoint)
        for env_name in ("development", "production"):
            sdk_headers = {"X-Environment-Key": demoshop_envs[env_name]["api_key"]}
            for ident in SYNTHETIC_IDENTITIES:
                id_r = client.post("/api/v1/identities/", headers=sdk_headers, json=ident)
                _raise_for_status(id_r, f"Upsert identity {ident['identifier']} in {env_name}")

        # 12. Environment Webhooks (development & production)
        for env_name in ("development", "production"):
            env_key = demoshop_envs[env_name]["api_key"]
            wh_list = client.get(f"/api/v1/environments/{env_key}/webhooks/", headers=token_headers)
            _raise_for_status(wh_list, f"List webhooks for {env_name}")
            urls = {w["url"] for w in _items(wh_list.json())}
            if webhook_url not in urls:
                wh_create = client.post(
                    f"/api/v1/environments/{env_key}/webhooks/",
                    headers=token_headers,
                    json={"url": webhook_url, "enabled": True, "secret": webhook_secret},
                )
                _raise_for_status(wh_create, f"Create webhook for {env_name}")

        # 13. FlagAtlas Self-Flags (FlagAtlas Control Org)
        self_feats_resp = client.get(
            f"/api/v1/projects/{self_project_id}/features/?page_size=100",
            headers=token_headers,
        )
        _raise_for_status(self_feats_resp, "List FlagAtlas Self-Flags")
        self_feats_by_name = {f["name"]: f for f in _items(self_feats_resp.json())}
        for sf in SELF_FLAGS:
            if sf["name"] not in self_feats_by_name:
                r = client.post(
                    f"/api/v1/projects/{self_project_id}/features/",
                    headers=token_headers,
                    json={
                        "name": sf["name"],
                        "type": "STANDARD",
                        "default_enabled": True,
                        "initial_value": "enabled",
                        "description": sf["description"],
                        "is_server_key_only": False,
                    },
                )
                _raise_for_status(r, f"Create self-flag {sf['name']}")

        # 14. Persist keys/IDs into .env
        env_updates = {
            "FLAGSMITH_URL": base_url,
            "FLAGSMITH_ADMIN_EMAIL": email,
            "FLAGSMITH_ADMIN_PASSWORD": password,
            "FLAGSMITH_USER_TOKEN": user_token,
            "FLAGSMITH_MASTER_API_KEY": existing_master_key,
            "FLAGSMITH_ORG_ID": str(demoshop_org_id),
            "FLAGSMITH_PROJECT_ID": str(demoshop_project_id),
            "FLAGSMITH_DEV_ENV_KEY": demoshop_envs["development"]["api_key"],
            "FLAGSMITH_STAGING_ENV_KEY": demoshop_envs["staging"]["api_key"],
            "FLAGSMITH_PROD_ENV_KEY": demoshop_envs["production"]["api_key"],
            "FLAGSMITH_PROD_SERVER_KEY": server_keys["production"],
            "DEMO_SHOP_CLIENT_KEY": demoshop_envs["production"]["api_key"],
            "DEMO_SHOP_SERVER_KEY": server_keys["production"],
            "FLAGATLAS_CONTROL_ORG_ID": str(control_org_id),
            "FLAGATLAS_SELF_PROJECT_ID": str(self_project_id),
            "FLAGATLAS_SELF_ENV_KEY": self_env["api_key"],
            "FLAGSMITH_WEBHOOK_SECRET": webhook_secret,
        }
        _upsert_env_file(ENV_PATH, env_updates)

    print(
        f"[seed] Complete: DemoShop org={demoshop_org_id}, project={demoshop_project_id}, "
        f"flags={len(DEMOSHOP_FLAGS)}, segments={len(SEGMENTS)}, identities={len(SYNTHETIC_IDENTITIES)}, "
        f"self_flags={len(SELF_FLAGS)} (org={control_org_id})."
    )
    flagsmith_ui_url = (env_cfg.get("FLAGSMITH_UI_URL") or "http://127.0.0.1:8080").rstrip("/")
    print("\n=== Flagsmith Seed Summary ===")
    print(f"{'Item':<26} | {'Value / Location'}")
    print("-" * 78)
    print(f"{'Flagsmith UI URL':<26} | {flagsmith_ui_url} (Docker mode: http://127.0.0.1:8000)")
    print(f"{'Flagsmith API URL':<26} | {base_url}")
    print(f"{'Admin Email':<26} | {email} (password in .env: FLAGSMITH_ADMIN_PASSWORD)")
    print(f"{'DemoShop Org / Project':<26} | DemoShop Org (id={demoshop_org_id}) / DemoShop (id={demoshop_project_id})")
    print(f"{'Self-Flags Org / Project':<26} | FlagAtlas Control Org (id={control_org_id}) / FlagAtlas Self-Flags (id={self_project_id})")
    print(f"{'Environments':<26} | development, staging, production")
    print(f"{'Client Keys (.env)':<26} | DEMO_SHOP_CLIENT_KEY, FLAGSMITH_DEV_ENV_KEY, FLAGSMITH_STAGING_ENV_KEY, FLAGSMITH_PROD_ENV_KEY, FLAGATLAS_SELF_ENV_KEY")
    print(f"{'Server & Master (.env)':<26} | DEMO_SHOP_SERVER_KEY, FLAGSMITH_PROD_SERVER_KEY, FLAGSMITH_MASTER_API_KEY")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
