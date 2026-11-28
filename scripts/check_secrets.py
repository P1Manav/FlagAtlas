"""Secrets scanner for FlagAtlas codebase."""

import re
import subprocess
import sys
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]

SECRET_PATTERNS = [
    ("AWS Key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("GitHub Token", re.compile(r"ghp_[0-9a-zA-Z]{36}")),
    ("Stripe Live Key", re.compile(r"sk_live_[0-9a-zA-Z]{24}")),
    ("Private Key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("Slack Token", re.compile(r"xox[baprs]-[0-9a-zA-Z]{10,48}")),
]

ALLOWED_SUBSTRINGS = [
    "sk_test_flagatlas_synthetic_",
    "ghp_FlagAtlasFake",
    "example.invalid",
    "placeholder",
    "demo",
    "synthetic",
    "real_prefix",
]


def run_scan() -> int:
    res = subprocess.run(["git", "ls-files"], cwd=WORKSPACE_ROOT, capture_output=True, text=True, check=True)
    files = res.stdout.splitlines()

    violations = []
    for f in files:
        p = WORKSPACE_ROOT / f
        if not p.exists() or p.is_dir():
            continue
        try:
            content = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for line_num, line in enumerate(content.splitlines(), start=1):
            for label, pat in SECRET_PATTERNS:
                m = pat.search(line)
                if m:
                    match_str = m.group(0)
                    if any(allowed in line for allowed in ALLOWED_SUBSTRINGS):
                        continue
                    violations.append((f, line_num, label, match_str[:16]))

    if violations:
        print(f"FAILED: Found {len(violations)} secret violation(s):")
        for v in violations:
            print(f"  {v[0]}:{v[1]} [{v[2]}] {v[3]}...")
        return 1
    else:
        print(f"PASSED: Scanned {len(files)} tracked files. Zero real secrets or unapproved tokens found.")
        return 0


if __name__ == "__main__":
    sys.exit(run_scan())
