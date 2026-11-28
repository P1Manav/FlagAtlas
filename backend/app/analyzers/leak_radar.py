"""Leak Radar: Secrets Detection, PII Masking, and Denylist Scanning."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.config import WORKSPACE_ROOT

DENYLIST_PATH = WORKSPACE_ROOT / "policies" / "denylist.txt"

# Regex patterns for credential & secret discovery
SECRET_PATTERNS = [
    ("aws_key", re.compile(r"\b(AKIA[0-9A-Z]{16})\b")),
    ("openai_key", re.compile(r"\b(sk-[a-zA-Z0-9_-]{20,})\b")),
    ("github_token", re.compile(r"\b(gh[pousr]_[a-zA-Z0-9]{36,})\b")),
    ("generic_sk_test", re.compile(r"\b(sk_test_[a-zA-Z0-9_-]{10,})\b")),
    ("rsa_private_key", re.compile(r"-----BEGIN (?:RSA )?PRIVATE KEY-----")),
    ("generic_api_key", re.compile(r"\b(?:api[_-]?key|secret[_-]?token)[\"']?\s*[:=]\s*[\"']([a-zA-Z0-9_-]{16,})[\"']", re.IGNORECASE)),
]

# PII patterns
PII_PATTERNS = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("phone", re.compile(r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b")),
    ("aadhaar", re.compile(r"\b\d{4}[ -]\d{4}[ -]\d{4}\b|\b\d{12}\b")),
    ("pan", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("in_mobile", re.compile(r"\b(?:\+91[\s-]?)?[6-9]\d{9}\b")),
]


def load_denylist() -> set[str]:
    """Load unreleased feature codenames."""
    if not DENYLIST_PATH.exists():
        return set()
    names = set()
    for line in DENYLIST_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
        clean = line.strip().lower()
        if clean and not clean.startswith("#"):
            names.add(clean)
    return names


def mask_secret(value: str) -> str:
    """Mask credentials while preserving recognizable prefix/suffix."""
    s = str(value)
    if len(s) <= 8:
        return "****"
    return f"{s[:4]}...***...{s[-4:]}"


def sanitize_text(text: str) -> str:
    """Replace all discovered secrets and high-risk PII (Aadhaar, PAN, SSN, mobile) in text with masked versions."""
    res = text
    for _, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(res):
            secret_str = match.group(0)
            res = res.replace(secret_str, mask_secret(secret_str))
    for cat, pattern in PII_PATTERNS:
        if cat != "email":
            for match in pattern.finditer(res):
                pii_str = match.group(0)
                res = res.replace(pii_str, mask_secret(pii_str))
    return res


def sanitize_data(data: Any) -> Any:
    """Recursively sanitize dicts/lists/strings to ensure no raw secret leaks."""
    if isinstance(data, str):
        return sanitize_text(data)
    if isinstance(data, list):
        return [sanitize_data(x) for x in data]
    if isinstance(data, dict):
        return {k: sanitize_data(v) for k, v in data.items()}
    return data


def scan_for_leaks(text: str, context_label: str = "") -> list[dict[str, Any]]:
    """Scan string content for secrets, PII, and return finding details."""
    findings: list[dict[str, Any]] = []
    if not text or not isinstance(text, str):
        return findings

    # Check secrets
    for cat, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            findings.append(
                {
                    "category": "secret",
                    "type": cat,
                    "matched": mask_secret(raw),
                    "context": context_label,
                    "severity": "critical",
                    "description": f"Potential {cat} credential detected in {context_label}",
                }
            )

    # Check PII
    for cat, pattern in PII_PATTERNS:
        for match in pattern.finditer(text):
            raw = match.group(0)
            findings.append(
                {
                    "category": "pii",
                    "type": cat,
                    "matched": mask_secret(raw),
                    "context": context_label,
                    "severity": "high",
                    "description": f"PII {cat} detected in {context_label}",
                }
            )

    return findings


def check_denylist(flag_name: str, description: str = "") -> list[dict[str, Any]]:
    """Check flag against unreleased feature codenames."""
    denylist = load_denylist()
    findings: list[dict[str, Any]] = []
    fname = flag_name.lower()
    desc = description.lower()

    for item in denylist:
        if item in fname or item in desc:
            findings.append(
                {
                    "category": "denylist",
                    "type": "unreleased_codename",
                    "matched": item,
                    "context": f"flag:{flag_name}",
                    "severity": "high",
                    "description": f"Flag matches unreleased feature codename '{item}'",
                }
            )
    return findings
