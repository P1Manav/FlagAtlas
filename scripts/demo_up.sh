#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "[demo_up] Bringing up FlagAtlas + Flagsmith UI + DemoShop..."
"${SCRIPT_DIR}/start_local.sh" --seed --with-flagsmith-ui

wait_url() {
    local name="$1"
    local url="$2"
    for _ in $(seq 1 60); do
        if curl -fsS "${url}" >/dev/null 2>&1; then
            printf "  [OK] %-22s %s\n" "${name}" "${url}"
            return 0
        fi
        sleep 0.5
    done
    echo "Service '${name}' failed health check at ${url}" >&2
    return 1
}

echo "[demo_up] Verifying health endpoints..."
wait_url "Flagsmith API" "http://127.0.0.1:8000/version/"
wait_url "Flagsmith UI" "http://127.0.0.1:8080/health"
wait_url "DemoShop" "http://127.0.0.1:8200/health"
wait_url "FlagAtlas Backend" "http://127.0.0.1:8100/health"
wait_url "FlagAtlas Dashboard" "http://127.0.0.1:5173/"

cat <<'EOF'

=== FlagAtlas Demo Stack Ready ===
  Flagsmith Dashboard : http://127.0.0.1:8080  (Docker mode: http://127.0.0.1:8000)
  Flagsmith API       : http://127.0.0.1:8000
  DemoShop Storefront : http://127.0.0.1:8200
  Scenario Lab        : http://127.0.0.1:8200/lab
  FlagAtlas Dashboard : http://127.0.0.1:5173
  FlagAtlas API Docs  : http://127.0.0.1:8100/docs

Next step: Open http://127.0.0.1:5173, log in using credentials from .env, and follow Start Here -> Run Guided Tour (or docs/DEMO_FLOW.md).
EOF
