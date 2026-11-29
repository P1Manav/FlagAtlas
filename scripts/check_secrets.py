"""Secrets scanner for FlagAtlas codebase."""

import fnmatch
import os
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


def get_files_to_scan() -> list[str]:
    """Retrieve tracked files via git ls-files, or fall back to filesystem walk respecting .gitignore."""
    try:
        res = subprocess.run(["git", "ls-files"], cwd=WORKSPACE_ROOT, capture_output=True, text=True, check=True)
        files = [f.strip() for f in res.stdout.splitlines() if f.strip()]
        if files:
            return files
    except Exception:
        pass

    # Fallback when not inside a git repository or git is unavailable
    ignored_dirs = {
        ".git", "node_modules", ".venv", "venv", ".runtime", "dist",
        "__pycache__", ".pytest_cache", "flagsmith", "demo_video", "htmlcov", "models",
        ".next", ".turbo", "coverage"
    }
    ignored_patterns = []
    gitignore = WORKSPACE_ROOT / ".gitignore"
    if gitignore.exists():
        for line in gitignore.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            ignored_patterns.append(line.rstrip("/"))

    scanned_files = []
    for root, dirs, files_in_dir in os.walk(WORKSPACE_ROOT):
        dirs[:] = [
            d for d in dirs
            if d not in ignored_dirs
            and not any(fnmatch.fnmatch(d, pat) for pat in ignored_patterns)
        ]
        rel_root = Path(root).relative_to(WORKSPACE_ROOT)
        for fname in files_in_dir:
            rel_file = rel_root / fname if str(rel_root) != "." else Path(fname)
            rel_path_str = str(rel_file).replace("\\", "/")
            if any(fnmatch.fnmatch(fname, pat) or fnmatch.fnmatch(rel_path_str, pat) or fnmatch.fnmatch(f"/{rel_path_str}", pat) for pat in ignored_patterns):
                continue
            scanned_files.append(rel_path_str)
    return scanned_files


def run_scan() -> int:
    files = get_files_to_scan()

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
