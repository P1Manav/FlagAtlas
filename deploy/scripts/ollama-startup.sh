#!/usr/bin/env bash
# Startup script for Ollama AI Copilot VM on Google Cloud Compute Engine
# Installs Ollama, binds to VPC internal network, pulls quantized model,
# and installs a 2-hour idle auto-shutdown safety monitor to conserve cloud credits.

set -euo pipefail

LOG_FILE="/var/log/ollama-startup.log"
exec > >(tee -a "$LOG_FILE") 2>&1

echo "[$(date -u --rfc-3339=seconds)] Starting Ollama VM initialization..."

MODEL_NAME="${1:-qwen2.5:7b}"

# 1. Update OS and install curl
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y --no-install-recommends curl jq

# 2. Install Ollama if not present
if ! command -v ollama >/dev/null 2>&1; then
    echo "[$(date -u --rfc-3339=seconds)] Downloading and installing official Ollama binary..."
    curl -fsSL https://ollama.com/install.sh | sh
fi

# 3. Configure Ollama systemd service to listen on 0.0.0.0 (strictly restricted by VPC firewall)
mkdir -p /etc/systemd/system/ollama.service.d
cat <<'EOF' > /etc/systemd/system/ollama.service.d/override.conf
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_ORIGINS=*"
Environment="OLLAMA_KEEP_ALIVE=60m"
EOF

systemctl daemon-reload
systemctl enable ollama
systemctl restart ollama

# 4. Wait for Ollama service readiness
echo "[$(date -u --rfc-3339=seconds)] Waiting for Ollama local socket on http://127.0.0.1:11434/api/version..."
MAX_RETRIES=20
COUNT=0
while [ $COUNT -lt $MAX_RETRIES ]; do
    if curl -s -f "http://127.0.0.1:11434/api/version" >/dev/null 2>&1; then
        echo "[$(date -u --rfc-3339=seconds)] Ollama server is online!"
        break
    fi
    sleep 2
    COUNT=$((COUNT + 1))
done

# 5. Pull model
echo "[$(date -u --rfc-3339=seconds)] Pulling quantized model: ${MODEL_NAME}..."
ollama pull "${MODEL_NAME}"

# Warm up model into memory
echo "[$(date -u --rfc-3339=seconds)] Warming up model ${MODEL_NAME}..."
curl -s -X POST http://127.0.0.1:11434/api/generate \
  -H "Content-Type: application/json" \
  -d "{\"model\": \"${MODEL_NAME}\", \"prompt\": \"healthcheck\", \"stream\": false, \"keep_alive\": \"60m\"}" > /dev/null || true

# 6. Install Idle Auto-Shutdown Monitor (Cost Safety Guardrail)
# If no active inference calls or user SSH sessions are detected for 2 hours,
# the VM powers down automatically to prevent draining cloud promotional credits.
cat <<'EOF' > /usr/local/bin/flagatlas-idle-shutdown.sh
#!/usr/bin/env bash
# Idle shutdown check: powers off instance if idle for >120 minutes
IDLE_THRESHOLD_SECONDS=7200
STATE_FILE="/tmp/flagatlas_last_active"

# Check if any SSH sessions exist
if who | grep -q "pts"; then
    date +%s > "$STATE_FILE"
    exit 0
fi

# Check Ollama active model processes
RUNNING_MODELS=$(curl -s http://127.0.0.1:11434/api/ps 2>/dev/null | jq '.models | length' 2>/dev/null || echo "0")
if [ "$RUNNING_MODELS" -gt 0 ]; then
    # Activity detected, update state
    date +%s > "$STATE_FILE"
    exit 0
fi

# If state file does not exist, initialize it
if [ ! -f "$STATE_FILE" ]; then
    date +%s > "$STATE_FILE"
    exit 0
fi

LAST_ACTIVE=$(cat "$STATE_FILE")
CURRENT_TIME=$(date +%s)
ELAPSED=$((CURRENT_TIME - LAST_ACTIVE))

if [ "$ELAPSED" -ge "$IDLE_THRESHOLD_SECONDS" ]; then
    echo "[$(date)] Idle threshold ($IDLE_THRESHOLD_SECONDS s) exceeded. Powering off to conserve credits..." >> /var/log/flagatlas-idle-shutdown.log
    sync
    /sbin/poweroff
fi
EOF

chmod +x /usr/local/bin/flagatlas-idle-shutdown.sh

# Install cron job running every 15 minutes
(crontab -l 2>/dev/null || true; echo "*/15 * * * * /usr/local/bin/flagatlas-idle-shutdown.sh") | crontab -

echo "[$(date -u --rfc-3339=seconds)] Ollama VM initialization complete with cost-guard auto-shutdown active."
