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

PHONE_FORMATTED_PATTERN = re.compile(
    r"\b(?:\+?1[-. ]?)?\(\d{3}\)[-. ]?\d{3}[-. ]?\d{4}\b|\b(?:\+?1[-. ])\d{3}[-. ]\d{3}[-. ]\d{4}\b|\b\d{3}[-. ]\d{3}[-. ]\d{4}\b|\b\d{3}\.\d{3}\.\d{4}\b"
)

# PII patterns (standard formats)
PII_PATTERNS = [
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b")),
    ("ssn", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
    ("phone", PHONE_FORMATTED_PATTERN),
    ("pan", re.compile(r"\b[A-Z]{5}[0-9]{4}[A-Z]\b")),
    ("aadhaar", re.compile(r"\b[2-9]\d{3}[ -]\d{4}[ -]\d{4}\b|\b[2-9]\d{11}\b")),
    ("in_mobile", re.compile(r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]\d{5}|(?:\+91[\s-]?)?[6-9]\d{2}[\s-]\d{3}[\s-]\d{4}|\+91[\s-]?[6-9]\d{9}|\b[6-9]\d{9}\b")),
]

# Verhoeff checksum lookup tables for Aadhaar number validation
VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]

VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]

VERHOEFF_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]

AADHAAR_CANDIDATE_PATTERN = re.compile(r"\b[2-9]\d{3}[ -]\d{4}[ -]\d{4}\b|\b[2-9]\d{11}\b")
AADHAAR_CONTEXT_PATTERN = re.compile(
    r"\b(aadhaar|aadhar|uidai|uid|national[-_ ]?id|citizen[-_ ]?id|govt[-_ ]?id|kyc)\b",
    re.IGNORECASE,
)
IN_MOBILE_CANDIDATE_PATTERN = re.compile(
    r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]\d{5}|(?:\+91[\s-]?)?[6-9]\d{2}[\s-]\d{3}[\s-]\d{4}|\+91[\s-]?[6-9]\d{9}|\b[6-9]\d{9}\b"
)
MOBILE_CONTEXT_PATTERN = re.compile(
    r"\b(mobile|phone|cell|contact|call|sms|tel|telephone|whatsapp|ph)\b",
    re.IGNORECASE,
)


def validate_verhoeff(num_str: str) -> bool:
    """Validate a 12-digit number using the Verhoeff checksum algorithm.

    Aadhaar numbers are 12 digits, cannot begin with 0 or 1, and satisfy Verhoeff.
    """
    clean = "".join(c for c in str(num_str) if c.isdigit())
    if len(clean) != 12:
        return False
    if clean[0] in ("0", "1"):
        return False
    c = 0
    for i, digit in enumerate(reversed(clean)):
        c = VERHOEFF_D[c][VERHOEFF_P[i % 8][int(digit)]]
    return c == 0


def generate_verhoeff(num_str: str) -> str:
    """Generate the Verhoeff check digit for an 11-digit string."""
    clean = "".join(c for c in str(num_str) if c.isdigit())
    c = 0
    for i, digit in enumerate(reversed(clean)):
        c = VERHOEFF_D[c][VERHOEFF_P[(i + 1) % 8][int(digit)]]
    return str(VERHOEFF_INV[c])


def find_pii_matches(text: str, context_label: str = "") -> list[tuple[str, str]]:
    """Find validated PII matches in text, returning list of (category, matched_string)."""
    matches: list[tuple[str, str]] = []
    if not text or not isinstance(text, str):
        return matches

    combined_context = f"{context_label} {text}"

    # 1. Standard regex PII (email, SSN, US phone, PAN)
    for cat in ("email", "ssn", "phone", "pan"):
        pattern = dict(PII_PATTERNS)[cat]
        for m in pattern.finditer(text):
            matches.append((cat, m.group(0)))

    # 2. Aadhaar with Verhoeff checksum & separator/context requirement
    has_aadhaar_context = bool(AADHAAR_CONTEXT_PATTERN.search(combined_context))
    for m in AADHAAR_CANDIDATE_PATTERN.finditer(text):
        raw = m.group(0)
        has_separator = (" " in raw or "-" in raw)
        # Bare 12-digit numbers require context
        if not has_separator and not has_aadhaar_context:
            continue
        if validate_verhoeff(raw):
            matches.append(("aadhaar", raw))

    # 3. Indian mobile with separator/prefix or context requirement
    has_mobile_context = bool(MOBILE_CONTEXT_PATTERN.search(combined_context))
    for m in IN_MOBILE_CANDIDATE_PATTERN.finditer(text):
        raw = m.group(0)
        has_formatting = ("+91" in raw or " " in raw or "-" in raw)
        # Bare 10-digit numbers require mobile context
        if not has_formatting and not has_mobile_context:
            continue
        matches.append(("in_mobile", raw))

    return matches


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


def sanitize_text(text: str, context_label: str = "") -> str:
    """Replace all discovered secrets and high-risk PII (Aadhaar, PAN, SSN, mobile) in text with masked versions."""
    res = text
    for _, pattern in SECRET_PATTERNS:
        for match in pattern.finditer(res):
            secret_str = match.group(0)
            res = res.replace(secret_str, mask_secret(secret_str))
    pii_matches = find_pii_matches(res, context_label=context_label)
    for cat, pii_str in pii_matches:
        if cat != "email":
            res = res.replace(pii_str, mask_secret(pii_str))
    return res


def sanitize_data(data: Any, context_label: str = "") -> Any:
    """Recursively sanitize dicts/lists/strings to ensure no raw secret leaks."""
    if isinstance(data, str):
        return sanitize_text(data, context_label=context_label)
    if isinstance(data, list):
        return [sanitize_data(x, context_label=context_label) for x in data]
    if isinstance(data, dict):
        return {k: sanitize_data(v, context_label=f"{context_label}.{k}" if context_label else str(k)) for k, v in data.items()}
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

    # Check validated PII
    pii_matches = find_pii_matches(text, context_label=context_label)
    for cat, raw in pii_matches:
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
