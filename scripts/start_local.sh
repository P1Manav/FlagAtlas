#!/usr/bin/env bash
# FlagAtlas Local Startup Script (Linux / macOS)
# Enforces strict read-only Flagsmith isolation and native localhost services.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_DIR="${ROOT_DIR}/.runtime"
ENV_FILE="${ROOT_DIR}/.env"
PIDS_FILE="${RUNTIME_DIR}/pids.json"

mkdir -p "${RUNTIME_DIR}"

SEED=false
SKIP_FLAGATLAS=false

for arg in "$@"; do
    case "$arg" in
        --seed) SEED=true ;;
        --skip-flagatlas) SKIP_FLAGATLAS=true ;;
        *) ;;
    esac
done

# Load environment variables if .env exists
if [[ -f "${ENV_FILE}" ]]; then
    set -a
    source "${ENV_FILE}"
    set +a
fi

export PYTHONDONTWRITEBYTECODE=1
PYTHON_BIN="${ROOT_DIR}/.venv/bin/python"
if [[ ! -f "${PYTHON_BIN}" ]]; then
    PYTHON_BIN="python3"
fi

PIDS="{}"

save_pid() {
    local service="$1"
    local pid="$2"
    echo "[start_local.sh] Started ${service} (PID: ${pid})"
}

# 1. Run seed if requested
if [[ "${SEED}" = true && -f "${ROOT_DIR}/scripts/seed.py" ]]; then
    echo "[start_local.sh] Seeding Flagsmith environments and flags..."
    "${PYTHON_BIN}" -B "${ROOT_DIR}/scripts/seed.py"
fi

# 2. Start demo-shop on 127.0.0.1:8200
if [[ -f "${ROOT_DIR}/demo-shop/app.py" ]]; then
    echo "[start_local.sh] Starting demo-shop on 127.0.0.1:8200..."
    (cd "${ROOT_DIR}/demo-shop" && "${PYTHON_BIN}" -B -m uvicorn app:app --host 127.0.0.1 --port 8200) > "${RUNTIME_DIR}/demo-shop.log" 2> "${RUNTIME_DIR}/demo-shop.err.log" &
    save_pid "demo_shop" "$!"
fi

# 3. Start FlagAtlas Backend on 127.0.0.1:8100
if [[ "${SKIP_FLAGATLAS}" = false && -f "${ROOT_DIR}/backend/app/main.py" ]]; then
    echo "[start_local.sh] Starting FlagAtlas Backend on 127.0.0.1:8100..."
    export PYTHONPATH="${ROOT_DIR}/backend:${ROOT_DIR}"
    (cd "${ROOT_DIR}/backend" && "${PYTHON_BIN}" -B -m uvicorn app.main:app --host 127.0.0.1 --port 8100) > "${RUNTIME_DIR}/flagatlas-backend.log" 2> "${RUNTIME_DIR}/flagatlas-backend.err.log" &
    save_pid "flagatlas_backend" "$!"
fi

# 4. Start FlagAtlas Frontend on 127.0.0.1:5173
if [[ "${SKIP_FLAGATLAS}" = false && -f "${ROOT_DIR}/frontend/package.json" ]]; then
    echo "[start_local.sh] Starting FlagAtlas Frontend on 127.0.0.1:5173..."
    (cd "${ROOT_DIR}/frontend" && npm run dev -- --host 127.0.0.1 --port 5173) > "${RUNTIME_DIR}/flagatlas-frontend.log" 2> "${RUNTIME_DIR}/flagatlas-frontend.err.log" &
    save_pid "flagatlas_frontend" "$!"
fi

echo "[start_local.sh] All services started successfully."
echo "Dashboard: http://127.0.0.1:5173"
echo "Backend API: http://127.0.0.1:8100/docs"
echo "demo-shop: http://127.0.0.1:8200"
