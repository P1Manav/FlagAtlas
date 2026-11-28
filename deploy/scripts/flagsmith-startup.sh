#!/usr/bin/env bash
# Startup script for Self-Hosted Flagsmith VM on Google Cloud Compute Engine
# Sets up Docker, PostgreSQL 15, and Flagsmith open-source stack.

set -euo pipefail

LOG_FILE="/var/log/flagsmith-startup.log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "[$(date -u --rfc-3339=seconds)] Starting Flagsmith VM initialization..."

# 1. Update OS and install prerequisites
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    gnupg \
    lsb-release \
    jq

# 2. Install Docker and Docker Compose Plugin
if ! command -v docker >/dev/null 2>&1; then
    echo "[$(date -u --rfc-3339=seconds)] Installing Docker Engine..."
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
    chmod a+r /etc/apt/keyrings/docker.gpg

    echo \
      "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
      $(lsb_release -cs) stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null

    apt-get update -y
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable docker
    systemctl start docker
fi

# 3. Create persistent directories
FLAGSMITH_DIR="/opt/flagsmith"
mkdir -p "${FLAGSMITH_DIR}/data/pgdata"
chmod 700 "${FLAGSMITH_DIR}/data/pgdata"

# 4. Generate local random secret if not already present
SECRET_FILE="${FLAGSMITH_DIR}/.django_secret"
if [ ! -f "$SECRET_FILE" ]; then
    openssl rand -hex 32 > "$SECRET_FILE"
    chmod 600 "$SECRET_FILE"
fi
DJANGO_SECRET=$(cat "$SECRET_FILE")

# 5. Write Docker Compose specification
cat <<'EOF' > "${FLAGSMITH_DIR}/docker-compose.yml"
services:
  postgres:
    image: postgres:15.5-alpine
    restart: unless-stopped
    environment:
      POSTGRES_PASSWORD: flagsmith_secure_pass_change_in_prod
      POSTGRES_DB: flagsmith
      POSTGRES_USER: postgres
    volumes:
      - ./data/pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -d flagsmith -U postgres"]
      interval: 3s
      timeout: 3s
      retries: 20
      start_period: 15s

  migrate-db:
    image: docker.flagsmith.com/flagsmith/flagsmith:latest
    command: ["migrate"]
    environment:
      DATABASE_URL: postgresql://postgres:flagsmith_secure_pass_change_in_prod@postgres:5432/flagsmith
      DJANGO_SECRET_KEY: __DJANGO_SECRET__
      DJANGO_ALLOWED_HOSTS: "*"
      FLAGSMITH_DOMAIN: 10.10.0.10:8000
    depends_on:
      postgres:
        condition: service_healthy

  flagsmith:
    image: docker.flagsmith.com/flagsmith/flagsmith:latest
    restart: unless-stopped
    command: ["serve"]
    environment:
      DATABASE_URL: postgresql://postgres:flagsmith_secure_pass_change_in_prod@postgres:5432/flagsmith
      USE_POSTGRES_FOR_ANALYTICS: "true"
      ENVIRONMENT: production
      DJANGO_ALLOWED_HOSTS: "*"
      FLAGSMITH_DOMAIN: 10.10.0.10:8000
      DJANGO_SECRET_KEY: __DJANGO_SECRET__
      TASK_RUN_METHOD: TASK_PROCESSOR
      PROMETHEUS_ENABLED: "true"
      ENABLE_TELEMETRY: "false"
      PREVENT_SIGNUP: "false"
      ALLOW_REGISTRATION_WITHOUT_INVITE: "true"
      ENABLE_ADMIN_ACCESS_USER_PASS: "true"
      SSRF_ALLOWED_HOSTS: "10.10.0.0/16,localhost,127.0.0.1"
    ports:
      - "0.0.0.0:8000:8000"
    healthcheck:
      test: ["CMD-SHELL", "python -c 'import urllib.request; urllib.request.urlopen(\"http://127.0.0.1:8000/health/readiness/\")'"]
      interval: 5s
      timeout: 3s
      retries: 20
      start_period: 20s
    depends_on:
      migrate-db:
        condition: service_completed_successfully

  flagsmith-task-processor:
    image: docker.flagsmith.com/flagsmith/flagsmith:latest
    restart: unless-stopped
    command: ["run-task-processor"]
    environment:
      DATABASE_URL: postgresql://postgres:flagsmith_secure_pass_change_in_prod@postgres:5432/flagsmith
      DJANGO_SECRET_KEY: __DJANGO_SECRET__
      DJANGO_ALLOWED_HOSTS: "*"
    depends_on:
      migrate-db:
        condition: service_completed_successfully
EOF

sed -i "s/__DJANGO_SECRET__/${DJANGO_SECRET}/g" "${FLAGSMITH_DIR}/docker-compose.yml"

# 6. Launch stack via Docker Compose
cd "${FLAGSMITH_DIR}"
echo "[$(date -u --rfc-3339=seconds)] Pulling images and starting Flagsmith containers..."
docker compose pull
docker compose up -d

# 7. Wait for Flagsmith readiness
echo "[$(date -u --rfc-3339=seconds)] Waiting for Flagsmith readiness on http://127.0.0.1:8000/health/readiness/..."
MAX_RETRIES=40
COUNT=0
while [ $COUNT -lt $MAX_RETRIES ]; do
    if curl -s -f "http://127.0.0.1:8000/health/readiness/" >/dev/null 2>&1; then
        echo "[$(date -u --rfc-3339=seconds)] Flagsmith is healthy and ready!"
        exit 0
    fi
    sleep 3
    COUNT=$((COUNT + 1))
done

echo "[$(date -u --rfc-3339=seconds)] Warning: Flagsmith readiness probe timed out after 120s. Check docker compose logs."
docker compose logs --tail=50
exit 1
