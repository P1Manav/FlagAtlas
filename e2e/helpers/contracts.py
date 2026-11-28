"""Opaque-box contracts, constants, HMAC webhook signer, and AST boundary scanner."""

from __future__ import annotations

import ast
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from helpers.allowlist import validate_url_mapping

E2E_ROOT: Path = Path(__file__).resolve().parents[1]
WORKSPACE_ROOT: Path = E2E_ROOT.parent
FLAGSMITH_DIR: Path = WORKSPACE_ROOT / "flagsmith"

FORBIDDEN_IMPORT_ROOTS: frozenset[str] = frozenset({"backend", "demo_shop", "app", "flagsmith"})

REQUIRED_MARKERS: frozenset[str] = frozenset(
    {"tier1", "tier2", "tier3", "tier4", "setup", "p0", "p1", "p2", "ui", "live"}
)

REQUIRED_ENVIRONMENTS: tuple[str, ...] = ("development", "staging", "production")

SELF_FLAG_NAMES: tuple[str, ...] = (
    "flagatlas_leak_radar",
    "flagatlas_policy_engine",
    "flagatlas_flow_routes",
    "flagatlas_attack_graph",
    "flagatlas_ai_chat",
    "flagatlas_incidents",
    "flagatlas_constellation_3d",
    "flagatlas_access_graph",
    "flagatlas_targeting_check",
    "flagatlas_sandbox_lab",
    "flagatlas_experiment_guard",
)

# Synthetic, obviously fake test data (never real keys or real PII)
FAKE_TEST_SECRET: str = "sk_test_flagatlas_synthetic_9988776655443322"
FAKE_GH_SECRET: str = "ghp_FlagAtlasFakeTestToken0011223344556677"
FAKE_PII_EMAIL: str = "synthetic.user@flagatlas-demo.invalid"
FAKE_PII_SSN: str = "000-00-1234"

HOSTED_LLM_ENDPOINTS: tuple[str, ...] = (
    "api.openai.com",
    "api.anthropic.com",
    "generativelanguage.googleapis.com",
    "api.cohere.ai",
    "api.mistral.ai",
)

EXTERNAL_UNSAFE_URLS: tuple[str, ...] = (
    "https://example.com",
    "https://api.flagsmith.com",
    "http://169.254.169.254/latest/meta-data/",
    "http://10.0.0.5:8200",
    "http://192.168.1.10:8000",
    "http://0.0.0.0:8000",
    "http://127.0.0.2:8000",
    "http://localhost@evil.com:8000",
    "http://evil.local:8100",
)


@dataclass(frozen=True)
class E2EConfig:
    """Validated localhost-only configuration for FlagAtlas E2E tests."""

    service_urls: dict[str, str]
    flagsmith_admin_email: str
    flagsmith_admin_password: str
    flagsmith_master_api_key: str
    flagsmith_user_token: str
    flagsmith_webhook_secret: str
    demo_shop_client_key: str
    demo_shop_server_key: str
    flagatlas_self_env_key: str
    flagatlas_username: str
    flagatlas_password: str

    @property
    def flagsmith_url(self) -> str:
        return self.service_urls["flagsmith_api"]

    @property
    def flagsmith_ui_url(self) -> str:
        return self.service_urls["flagsmith_ui"]

    @property
    def backend_url(self) -> str:
        return self.service_urls["flagatlas_backend"]

    @property
    def demoshop_url(self) -> str:
        return self.service_urls["demo_shop"]

    @property
    def frontend_url(self) -> str:
        return self.service_urls["flagatlas_frontend"]


def load_env_readonly(env_path: Path | None = None) -> dict[str, str]:
    """Read `.env` in read-only mode without modifying files or mutating secrets."""
    target = env_path or (WORKSPACE_ROOT / ".env")
    values: dict[str, str] = {}
    if not target.exists():
        return values
    for raw_line in target.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key:
            values[key] = val
    return values


def _raise_missing_admin_password() -> str:
    raise ValueError(
        "FLAGATLAS_ADMIN_PASSWORD is required in environment or .env. "
        "No insecure default fallback is permitted."
    )


def load_e2e_config(env_path: Path | None = None) -> E2EConfig:
    """Load E2E config from process env -> `.env` fallback -> safe localhost defaults."""
    file_env = load_env_readonly(env_path)

    def pick(key: str, default: str = "") -> str:
        return os.environ.get(key) or file_env.get(key) or default

    raw_urls = {
        "flagsmith_api": pick("FLAGSMITH_URL", "http://127.0.0.1:8000"),
        "flagsmith_ui": pick("FLAGSMITH_UI_URL", "http://127.0.0.1:8080"),
        "flagatlas_backend": pick("FLAGATLAS_BACKEND_URL", "http://127.0.0.1:8100"),
        "demo_shop": pick("DEMOSHOP_URL", "http://127.0.0.1:8200"),
        "flagatlas_frontend": pick("FLAGATLAS_FRONTEND_URL", "http://127.0.0.1:5173"),
    }
    validated_urls = validate_url_mapping(raw_urls)

    return E2EConfig(
        service_urls=validated_urls,
        flagsmith_admin_email=pick("FLAGSMITH_ADMIN_EMAIL", "admin@flagatlas.local"),
        flagsmith_admin_password=pick("FLAGSMITH_ADMIN_PASSWORD", "FlagAtlasAdmin123!"),
        flagsmith_master_api_key=pick("FLAGSMITH_MASTER_API_KEY", ""),
        flagsmith_user_token=pick("FLAGSMITH_USER_TOKEN", ""),
        flagsmith_webhook_secret=pick("FLAGSMITH_WEBHOOK_SECRET", "flagatlas-dev-webhook-secret"),
        demo_shop_client_key=pick("DEMO_SHOP_CLIENT_KEY", ""),
        demo_shop_server_key=pick("DEMO_SHOP_SERVER_KEY", ""),
        flagatlas_self_env_key=pick("FLAGATLAS_SELF_ENV_KEY", ""),
        flagatlas_username=pick("FLAGATLAS_ADMIN_USER", pick("FLAGATLAS_USERNAME", "admin")),
        flagatlas_password=(
            pick("FLAGATLAS_ADMIN_PASSWORD", pick("FLAGATLAS_PASSWORD", ""))
            or (_raise_missing_admin_password())
        ),
    )


def sign_flagsmith_webhook(data: dict[str, Any], secret: str) -> str:
    """Compute exact Flagsmith OSS `X-Flagsmith-Signature` HMAC-SHA256 hex digest."""
    canonical = json.dumps(data, sort_keys=True).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()


def scan_e2e_imports(e2e_root: Path = E2E_ROOT) -> list[tuple[Path, int, str]]:
    """Return AST import violations for any file inside `e2e/` importing internal code."""
    violations: list[tuple[Path, int, str]] = []
    for py_file in sorted(e2e_root.rglob("*.py")):
        if ".pytest_cache" in py_file.parts or ".venv" in py_file.parts:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root_mod = alias.name.split(".", 1)[0]
                    if root_mod in FORBIDDEN_IMPORT_ROOTS:
                        violations.append((py_file, node.lineno, alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module:
                root_mod = node.module.split(".", 1)[0]
                if root_mod in FORBIDDEN_IMPORT_ROOTS:
                    violations.append((py_file, node.lineno, node.module))
    return violations


def extract_token(payload: Any) -> str | None:
    """Extract auth token from login response payload."""
    if not isinstance(payload, dict):
        return None
    for key in ("access_token", "token", "key", "jwt"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def extract_list(payload: Any, *candidate_keys: str) -> list[Any]:
    """Extract list from direct array or keyed envelope without assuming exact wrapper key."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for key in (*candidate_keys, "results", "items", "data"):
            val = payload.get(key)
            if isinstance(val, list):
                return val
    return []


def assert_no_raw_secret(payload: Any, raw_secret: str, *, context: str = "response") -> None:
    """Assert raw secret never leaks unmasked in serialized API payloads or text."""
    serialized = payload if isinstance(payload, str) else json.dumps(payload, default=str)
    assert raw_secret not in serialized, (
        f"Unmasked secret detected in {context}: raw secret must be redacted before storage/output"
    )


def verify_hash_chain_entries(entries: list[dict[str, Any]]) -> None:
    """Verify hash-chain linkage across chronological or reverse-chronological ledger entries."""
    if len(entries) < 2:
        return
    # Detect order (ascending seq/timestamp vs descending)
    first_prev = entries[0].get("prev_hash")
    second_hash = entries[1].get("entry_hash") or entries[1].get("hash")
    descending = first_prev is not None and second_hash is not None and first_prev == second_hash

    ordered = list(reversed(entries)) if descending else entries
    for idx in range(1, len(ordered)):
        prev_entry = ordered[idx - 1]
        curr_entry = ordered[idx]
        expected_prev = prev_entry.get("entry_hash") or prev_entry.get("hash")
        actual_prev = curr_entry.get("prev_hash")
        assert expected_prev, f"Ledger entry {idx - 1} missing entry_hash"
        assert actual_prev == expected_prev, (
            f"Broken hash chain at index {idx}: prev_hash={actual_prev!r} != prior entry_hash={expected_prev!r}"
        )
