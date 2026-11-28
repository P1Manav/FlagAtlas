"""FlagAtlas Configuration and Localhost Security Boundary."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

import bcrypt
from pydantic import model_validator
from pydantic_settings import BaseSettings

WORKSPACE_ROOT = Path(os.environ.get("WORKSPACE_ROOT", str(Path(__file__).resolve().parents[2]))).resolve()
ENV_FILE = WORKSPACE_ROOT / ".env"

LOCALHOST_ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})

INSECURE_JWT_PLACEHOLDERS = frozenset({
    "flagatlas-demo-jwt-secret-local-only-not-for-prod",
    "secret",
    "changeme",
    "jwt_secret",
})

INSECURE_PASSWORD_PLACEHOLDERS = frozenset({
    "FlagAtlasDashDemoPass123!",
    "admin",
    "password",
    "changeme",
})


def is_localhost_url(url: str) -> bool:
    """Validate that a URL targets strict localhost or authorized private boundary."""
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlsplit(url.strip())
        if parsed.scheme not in ("http", "https"):
            return False
        host = (parsed.hostname or "").strip().lower()
        if host in LOCALHOST_ALLOWED_HOSTS:
            return True
        # Also permit hosts explicitly allowlisted via environment variables
        extra_allowed = set(
            h.strip().lower() for h in os.environ.get("FLAGATLAS_SANDBOX_ALLOWLIST", "").split(",") if h.strip()
        ) | set(
            h.strip().lower() for h in os.environ.get("FLAGATLAS_ALLOWED_HOSTS", "").split(",") if h.strip()
        )
        if host in extra_allowed:
            return True
        return False
    except Exception:
        return False


def validate_target_url(url: str, label: str = "target_url") -> str:
    """Validate target URL or raise ValueError if non-localhost."""
    clean = url.strip() if url else ""
    if not is_localhost_url(clean):
        raise ValueError(
            f"Security policy violation: {label} ({url!r}) must target strict localhost (127.0.0.1 or localhost)."
        )
    return clean


class Settings(BaseSettings):
    """FlagAtlas Application Settings."""

    # Environment
    flagatlas_env: str = "dev"

    # Flagsmith Target
    flagsmith_url: str = "http://127.0.0.1:8000"
    flagsmith_admin_email: str = "admin@flagatlas.example.invalid"
    flagsmith_admin_password: str = "FlagAtlasDemoPass123!"
    flagsmith_user_token: str = ""
    flagsmith_master_api_key: str = ""
    flagsmith_org_id: int = 1
    flagsmith_project_id: int = 1
    flagsmith_dev_env_key: str = ""
    flagsmith_staging_env_key: str = ""
    flagsmith_prod_env_key: str = ""
    flagsmith_prod_server_key: str = ""
    flagsmith_webhook_secret: str = "flagatlas-demo-webhook-hmac-secret-not-for-prod"

    # FlagAtlas Control Org (Self-Flags)
    flagatlas_control_org_id: int = 2
    flagatlas_self_project_id: int = 2
    flagatlas_self_env_key: str = ""

    # Demo Shop Target
    demo_shop_url: str = "http://127.0.0.1:8200"
    demo_shop_client_key: str = ""
    demo_shop_server_key: str = ""

    # FlagAtlas Control Plane
    flagatlas_api_url: str = "http://127.0.0.1:8100"
    flagatlas_frontend_url: str = "http://127.0.0.1:5173"
    flagatlas_admin_username: str = "admin"
    flagatlas_admin_password: str = ""
    flagatlas_admin_password_hash: str = ""
    flagatlas_jwt_secret: str = ""
    flagatlas_ingest_key: str = ""
    flagatlas_db_path: str = str(WORKSPACE_ROOT / ".runtime" / "flagatlas.db")
    flagatlas_poll_interval_seconds: int = 5
    flagatlas_sandbox_allowlist: str = "127.0.0.1,localhost"
    flagatlas_public_demo: bool = False

    flagatlas_cookie_secure: bool | None = None

    # Local AI (Ollama / Local LLM)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b-instruct-q4_K_M"
    flagatlas_enable_embeddings: bool = True

    model_config = {
        "env_file": str(ENV_FILE) if ENV_FILE.exists() else None,
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }

    @model_validator(mode="after")
    def validate_security(self) -> Settings:
        is_dev = self.flagatlas_env.lower() in ("dev", "development", "test", "testing")

        if self.flagatlas_cookie_secure is None:
            self.flagatlas_cookie_secure = not is_dev

        # JWT Secret validation
        jwt_sec = (self.flagatlas_jwt_secret or "").strip()
        if not jwt_sec or jwt_sec in INSECURE_JWT_PLACEHOLDERS:
            if is_dev:
                # Generate a secure per-run secret in development/test mode
                self.flagatlas_jwt_secret = secrets.token_hex(32)
            else:
                raise ValueError(
                    "Security Startup Failure: FLAGATLAS_JWT_SECRET is unset or using a known placeholder. "
                    "Configure a strong secret in .env or set FLAGATLAS_ENV=dev for automatic per-run secret generation."
                )

        # Admin Password / Hash validation
        has_hash = bool((self.flagatlas_admin_password_hash or "").strip())
        plain_pwd = (self.flagatlas_admin_password or "").strip()

        if not has_hash:
            if not plain_pwd or plain_pwd in INSECURE_PASSWORD_PLACEHOLDERS:
                if is_dev:
                    # In dev/test mode with placeholder/missing password, generate a secure random password
                    dev_pwd = secrets.token_urlsafe(18)
                    self.flagatlas_admin_password = dev_pwd
                    self.flagatlas_admin_password_hash = bcrypt.hashpw(
                        dev_pwd.encode("utf-8"), bcrypt.gensalt(rounds=4)
                    ).decode("utf-8")
                    if self.flagatlas_env.lower() in ("dev", "development"):
                        try:
                            if ENV_FILE.exists():
                                lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
                                updated = False
                                new_lines = []
                                for line in lines:
                                    if line.strip().startswith("FLAGATLAS_ADMIN_PASSWORD="):
                                        new_lines.append(f"FLAGATLAS_ADMIN_PASSWORD={dev_pwd}")
                                        updated = True
                                    else:
                                        new_lines.append(line)
                                if not updated:
                                    new_lines.append(f"FLAGATLAS_ADMIN_PASSWORD={dev_pwd}")
                                ENV_FILE.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
                            else:
                                ENV_FILE.write_text(f"FLAGATLAS_ADMIN_PASSWORD={dev_pwd}\n", encoding="utf-8")
                            print(f"[SECURITY] Generated dev admin password and saved to .env: {dev_pwd}")
                        except Exception:
                            pass
                else:
                    raise ValueError(
                        "Security Startup Failure: FLAGATLAS_ADMIN_PASSWORD_HASH must be configured with a bcrypt hash. "
                        "Run `python scripts/make_admin_hash.py` or set FLAGATLAS_ENV=dev."
                    )
            else:
                # Strong plain password provided: compute bcrypt hash for constant-time comparison
                rounds = 4 if is_dev else 12
                self.flagatlas_admin_password_hash = bcrypt.hashpw(
                    plain_pwd.encode("utf-8"), bcrypt.gensalt(rounds=rounds)
                ).decode("utf-8")

        # Flagsmith Webhook Secret validation
        wh_sec = (self.flagsmith_webhook_secret or "").strip()
        default_wh_secret = "flagatlas-demo-webhook-hmac-secret-not-for-prod"
        if not wh_sec or wh_sec == default_wh_secret:
            if not is_dev:
                raise ValueError(
                    "Security Startup Failure: FLAGSMITH_WEBHOOK_SECRET is empty or using the default built-in secret in production. "
                    "Configure a strong secret in .env or environment variables."
                )
            else:
                import logging
                logging.getLogger("flagatlas.config").warning(
                    "[SECURITY WARNING] FLAGSMITH_WEBHOOK_SECRET is empty or using the default built-in secret. "
                    "This is permitted in development mode only; configure a dedicated secret in production."
                )

        return self


settings = Settings()
