"""Strict localhost-only URL allowlist validator for FlagAtlas E2E tests."""

from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import urlsplit

ALLOWED_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})
ALLOWED_SCHEMES: frozenset[str] = frozenset({"http", "https"})


class LocalhostAllowlistError(ValueError):
    """Raised when a configured or requested target URL is not strictly localhost."""


def validate_localhost_url(url: str, *, label: str = "target_url") -> str:
    """Validate that `url` uses http/https and targets strictly localhost.

    Rejects:
    - non-string or empty URLs
    - scheme-less URLs or non-HTTP schemes (file://, ftp://, javascript:, etc.)
    - userinfo (`@`) authority confusion (e.g. http://localhost@evil.com)
    - backslash parser confusion (`\\`) in authority
    - any hostname outside {"127.0.0.1", "localhost", "::1"}
    """
    if not isinstance(url, str):
        raise LocalhostAllowlistError(f"{label} must be a string, got {type(url).__name__}")
    if any(ch in url for ch in ("\r", "\n", "\x00")):
        raise LocalhostAllowlistError(f"{label} contains forbidden control characters")

    cleaned = url.strip()
    if not cleaned:
        raise LocalhostAllowlistError(f"{label} must not be empty")

    parsed = urlsplit(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise LocalhostAllowlistError(
            f"{label} rejected: scheme '{parsed.scheme}' not in {sorted(ALLOWED_SCHEMES)}"
        )

    if not parsed.netloc:
        raise LocalhostAllowlistError(f"{label} rejected: missing network location in '{cleaned}'")

    if "@" in parsed.netloc or "\\" in parsed.netloc:
        raise LocalhostAllowlistError(
            f"{label} rejected: userinfo '@' or backslash in authority '{parsed.netloc}'"
        )

    hostname = (parsed.hostname or "").lower()
    if hostname not in ALLOWED_HOSTS:
        raise LocalhostAllowlistError(
            f"{label} rejected: host '{hostname}' is not in localhost allowlist {sorted(ALLOWED_HOSTS)}"
        )

    return cleaned


def validate_url_mapping(urls: Mapping[str, str]) -> dict[str, str]:
    """Validate every URL in a mapping and return normalized dictionary."""
    return {name: validate_localhost_url(val, label=name) for name, val in urls.items()}
