"""Run the @pytest.mark.ui tests against live backend and frontend dev server."""

import os
import sys
import time
import subprocess
from pathlib import Path
from dotenv import dotenv_values

ROOT_DIR = Path(__file__).resolve().parent.parent


def wait_for_server(url: str, timeout: int = 15) -> bool:
    import urllib.request
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.5) as resp:
                if resp.status in (200, 304):
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def main() -> None:
    env_vals = {k: (v or "") for k, v in dotenv_values(ROOT_DIR / ".env").items()}
    for k, v in env_vals.items():
        if v and k not in os.environ:
            os.environ[k] = v

    os.environ.setdefault("FLAGATLAS_ENV", "dev")
    os.environ.setdefault("FLAGATLAS_SANDBOX_ALLOWLIST", "127.0.0.1,localhost")
    os.environ["E2E_REQUIRE_UI"] = "1"

    backend_proc = None
    frontend_proc = None

    try:
        if not wait_for_server("http://127.0.0.1:8100/health", timeout=2):
            print("[run_ui_tests] Starting backend on 127.0.0.1:8100...")
            backend_proc = subprocess.Popen(
                [sys.executable, "-B", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8100"],
                cwd=str(ROOT_DIR / "backend"),
                env={**os.environ, "PYTHONPATH": f"{ROOT_DIR / 'backend'};{ROOT_DIR}"},
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_for_server("http://127.0.0.1:8100/health", timeout=15)

        if not wait_for_server("http://127.0.0.1:5173", timeout=2):
            print("[run_ui_tests] Starting frontend on 127.0.0.1:5173...")
            frontend_proc = subprocess.Popen(
                ["npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
                cwd=str(ROOT_DIR / "frontend"),
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            wait_for_server("http://127.0.0.1:5173", timeout=15)

        extra_args = sys.argv[1:] if len(sys.argv) > 1 else ["e2e", "-m", "ui"]
        print(f"[run_ui_tests] Running pytest {' '.join(extra_args)} ...")
        res = subprocess.run(
            [sys.executable, "-B", "-m", "pytest", "-c", "e2e/pytest.ini"] + extra_args,
            cwd=str(ROOT_DIR),
            env=os.environ,
        )
        sys.exit(res.returncode)

    finally:
        if backend_proc:
            backend_proc.terminate()
        if frontend_proc:
            frontend_proc.terminate()


if __name__ == "__main__":
    main()
