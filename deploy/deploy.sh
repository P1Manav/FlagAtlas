#!/usr/bin/env bash
# ==============================================================================
# FlagAtlas - Automated Google Cloud Deployment Script
# Target: Cloud Run (Frontend & Backend) + Compute Engine (Flagsmith & Ollama)
# Region: asia-south1 (Mumbai)
# Hackathon: WeMakeDevs Toggle Wars Track 03
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Configuration & Defaults
PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || echo "")}"
REGION="${REGION:-asia-south1}"
ZONE="${ZONE:-asia-south1-a}"
VPC_NAME="${VPC_NAME:-flagatlas-vpc}"
SUBNET_NAME="${SUBNET_NAME:-flagatlas-subnet-mumbai}"
SUBNET_RANGE="10.10.0.0/24"
CONNECTOR_NAME="${CONNECTOR_NAME:-flagatlas-vpc-connector}"
CONNECTOR_RANGE="10.10.1.0/28"
AR_REPO="${AR_REPO:-flagatlas-docker}"

FLAGSMITH_VM="${FLAGSMITH_VM:-flagatlas-flagsmith-vm}"
FLAGSMITH_INTERNAL_IP="10.10.0.10"
FLAGSMITH_MACHINE_TYPE="${FLAGSMITH_MACHINE_TYPE:-e2-medium}"

OLLAMA_VM="${OLLAMA_VM:-flagatlas-ollama-vm}"
OLLAMA_INTERNAL_IP="10.10.0.20"
OLLAMA_MACHINE_TYPE="${OLLAMA_MACHINE_TYPE:-e2-standard-8}"
OLLAMA_MODEL="${OLLAMA_MODEL:-qwen2.5:7b}"

WITH_GPU=false
SKIP_VMS=false
FORCE=false

# ANSI Colors
BOLD="\033[1m"
GREEN="\033[0;32m"
CYAN="\033[0;36m"
YELLOW="\033[1;33m"
RED="\033[0;31m"
RESET="\033[0m"

usage() {
    cat <<EOF
${BOLD}Usage:${RESET} $0 [options]

${BOLD}Options:${RESET}
  --project-id <id>    GCP Project ID (defaults to active gcloud project)
  --region <region>    GCP Region (default: asia-south1)
  --zone <zone>        GCP Zone (default: asia-south1-a)
  --model <model>      Ollama model to pull (default: qwen2.5:7b; options: qwen2.5:3b, qwen2.5:7b)
  --with-gpu           Deploy Ollama with NVIDIA GPU (requires GPU quota and explicit confirmation)
  --skip-vms           Skip Flagsmith and Ollama VM creation (Cloud Run containers only)
  -y, --force          Proceed without interactive confirmation
  -h, --help           Display this help message

EOF
    exit 0
}

# Parse CLI arguments
while [[ $# -gt 0 ]]; do
    case "$1" in
        --project-id) PROJECT_ID="$2"; shift 2 ;;
        --region) REGION="$2"; shift 2 ;;
        --zone) ZONE="$2"; shift 2 ;;
        --model) OLLAMA_MODEL="$2"; shift 2 ;;
        --with-gpu) WITH_GPU=true; shift ;;
        --skip-vms) SKIP_VMS=true; shift ;;
        -y|--force) FORCE=true; shift ;;
        -h|--help) usage ;;
        *) echo -e "${RED}Unknown option: $1${RESET}"; usage ;;
    esac
done

echo -e "${BOLD}${CYAN}====================================================================${RESET}"
echo -e "${BOLD}${CYAN}   FlagAtlas Control Plane - Google Cloud Automated Deployment      ${RESET}"
echo -e "${BOLD}${CYAN}====================================================================${RESET}"

# 1. Validation & Safety Checks
if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}Error: GCP Project ID is not set. Run 'gcloud config set project <ID>' or pass --project-id <ID>.${RESET}"
    exit 1
fi

echo -e "Target GCP Project: ${GREEN}${PROJECT_ID}${RESET}"
echo -e "Target Region:      ${GREEN}${REGION} (${ZONE})${RESET}"
echo -e "Ollama Model:       ${GREEN}${OLLAMA_MODEL}${RESET}"
echo -e "GPU Enabled:        ${YELLOW}${WITH_GPU}${RESET}"
echo ""

# 2. Transparent Cost Breakdown
echo -e "${BOLD}Transparent Estimated Spend Breakdown (asia-south1 / Mumbai):${RESET}"
echo -e "┌─────────────────────────────────────┬──────────────────┬──────────────────┐"
echo -e "│ Resource                            │ Hourly / Active  │ Estimated Demo   │"
echo -e "├─────────────────────────────────────┼──────────────────┼──────────────────┤"
echo -e "│ Cloud Run (Frontend & Backend)      │ \$0.00 (On-demand)│ ~INR 200 / month │"
echo -e "│ Flagsmith VM (e2-medium, 30GB disk) │ \$0.034 / hr      │ ~INR 75 / day    │"
if [ "$WITH_GPU" = true ]; then
echo -e "│ Ollama VM (g2-standard-4 + L4 GPU)  │ \$0.70 / hr       │ ~INR 59 / hr     │"
else
echo -e "│ Ollama VM (e2-standard-8, 60GB disk)│ \$0.30 / hr       │ ~INR 25 / hr     │"
fi
echo -e "│ Serverless VPC Access Connector     │ \$0.020 / hr      │ ~INR 40 / day    │"
echo -e "│ Persistent Disks & Daily Snapshots  │ -                │ ~INR 20 / day    │"
echo -e "├─────────────────────────────────────┼──────────────────┼──────────────────┤"
echo -e "│ ${BOLD}Total Estimated 14-day Demo Spend${RESET}   │                  │ ${GREEN}${BOLD}~INR 2,500 - 3,500${RESET}│"
echo -e "│ (Your promotional credits balance:  │                  │ ~INR 29,000)     │"
echo -e "└─────────────────────────────────────┴──────────────────┴──────────────────┘"
echo -e "${YELLOW}> [!NOTE] Automatic cost safety guards active:${RESET}"
echo -e "  - Ollama VM includes a 2-hour idle shutdown cron job (/usr/local/bin/flagatlas-idle-shutdown.sh)."
echo -e "  - Cloud Run scales to zero instances when traffic ceases."
echo -e "  - Set budget alerts at INR 3,000 and INR 10,000 in GCP Console."
echo ""

if [ "$FORCE" = false ]; then
    read -p "Do you want to proceed with deployment in project '${PROJECT_ID}'? (y/N): " -r CONFIRM
    if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
        echo "Deployment aborted by user."
        exit 0
    fi
fi

# 3. Enable Required APIs
echo -e "\n${BOLD}[1/7] Enabling Required Google Cloud APIs...${RESET}"
gcloud services enable \
    run.googleapis.com \
    compute.googleapis.com \
    vpcaccess.googleapis.com \
    artifactregistry.googleapis.com \
    cloudbuild.googleapis.com \
    --project="${PROJECT_ID}"

# 4. Networking: VPC, Subnet, Firewall, and Serverless VPC Connector
echo -e "\n${BOLD}[2/7] Configuring VPC Network and Security Perimeter...${RESET}"

# VPC Network
if ! gcloud compute networks describe "${VPC_NAME}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating VPC network: ${VPC_NAME}..."
    gcloud compute networks create "${VPC_NAME}" \
        --subnet-mode=custom \
        --project="${PROJECT_ID}"
fi

# Subnet
if ! gcloud compute networks subnets describe "${SUBNET_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating subnet: ${SUBNET_NAME} (${SUBNET_RANGE})..."
    gcloud compute networks subnets create "${SUBNET_NAME}" \
        --network="${VPC_NAME}" \
        --region="${REGION}" \
        --range="${SUBNET_RANGE}" \
        --project="${PROJECT_ID}"
fi

# Internal Firewall Rule (strictly allow VPC communication between Cloud Run and VMs)
if ! gcloud compute firewall-rules describe "flagatlas-allow-internal" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating internal firewall rule..."
    gcloud compute firewall-rules create "flagatlas-allow-internal" \
        --network="${VPC_NAME}" \
        --allow="tcp:8000,tcp:11434,tcp:80,tcp:443,icmp" \
        --source-ranges="10.10.0.0/16" \
        --project="${PROJECT_ID}"
fi

# IAP SSH Firewall Rule (allows secure administrative SSH via IAP without public IPs)
if ! gcloud compute firewall-rules describe "flagatlas-allow-ssh" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating IAP SSH firewall rule..."
    gcloud compute firewall-rules create "flagatlas-allow-ssh" \
        --network="${VPC_NAME}" \
        --allow="tcp:22" \
        --source-ranges="35.235.240.0/20" \
        --project="${PROJECT_ID}"
fi

# Serverless VPC Access Connector (connects Cloud Run to VPC)
if ! gcloud compute networks vpc-access connectors describe "${CONNECTOR_NAME}" --region="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating Serverless VPC Access connector: ${CONNECTOR_NAME} (this may take ~2-3 mins)..."
    gcloud compute networks vpc-access connectors create "${CONNECTOR_NAME}" \
        --region="${REGION}" \
        --network="${VPC_NAME}" \
        --range="${CONNECTOR_RANGE}" \
        --min-instances=2 \
        --max-instances=3 \
        --machine-type=e2-micro \
        --project="${PROJECT_ID}"
fi

# 5. Compute Engine VMs: Flagsmith & Ollama
if [ "$SKIP_VMS" = false ]; then
    echo -e "\n${BOLD}[3/7] Provisioning Compute Engine VMs for Flagsmith and Ollama...${RESET}"

    # Persistent Disk Snapshot Policy
    if ! gcloud compute resource-policies list --regions="${REGION}" --project="${PROJECT_ID}" | grep -q "flagatlas-daily-snapshot"; then
        echo "Creating daily snapshot schedule for persistent disks..."
        gcloud compute resource-policies create snapshot-schedule flagatlas-daily-snapshot \
            --region="${REGION}" \
            --max-retention-days=7 \
            --daily-schedule \
            --start-time="04:00" \
            --project="${PROJECT_ID}" || true
    fi

    # Flagsmith VM
    if ! gcloud compute instances describe "${FLAGSMITH_VM}" --zone="${ZONE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
        echo "Creating Flagsmith VM: ${FLAGSMITH_VM} (${FLAGSMITH_INTERNAL_IP})..."
        gcloud compute instances create "${FLAGSMITH_VM}" \
            --zone="${ZONE}" \
            --machine-type="${FLAGSMITH_MACHINE_TYPE}" \
            --subnet="${SUBNET_NAME}" \
            --private-network-ip="${FLAGSMITH_INTERNAL_IP}" \
            --no-address \
            --image-family=ubuntu-2204-lts \
            --image-project=ubuntu-os-cloud \
            --boot-disk-size=30GB \
            --boot-disk-type=pd-balanced \
            --tags=flagsmith-server \
            --metadata-from-file="startup-script=${SCRIPT_DIR}/scripts/flagsmith-startup.sh" \
            --project="${PROJECT_ID}"
    else
        echo "Flagsmith VM already exists. Ensuring it is running..."
        gcloud compute instances start "${FLAGSMITH_VM}" --zone="${ZONE}" --project="${PROJECT_ID}" >/dev/null 2>&1 || true
    fi

    # Ollama VM
    if ! gcloud compute instances describe "${OLLAMA_VM}" --zone="${ZONE}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
        echo "Creating Ollama AI Copilot VM: ${OLLAMA_VM} (${OLLAMA_INTERNAL_IP})..."
        
        OLLAMA_ARGS=(
            "${OLLAMA_VM}"
            --zone="${ZONE}"
            --subnet="${SUBNET_NAME}"
            --private-network-ip="${OLLAMA_INTERNAL_IP}"
            --no-address
            --image-family=ubuntu-2204-lts
            --image-project=ubuntu-os-cloud
            --boot-disk-size=60GB
            --boot-disk-type=pd-balanced
            --tags=ollama-server
            --metadata-from-file="startup-script=${SCRIPT_DIR}/scripts/ollama-startup.sh"
            --project="${PROJECT_ID}"
        )

        if [ "$WITH_GPU" = true ]; then
            echo "Checking GPU quota in ${REGION}..."
            GPU_QUOTA=$(gcloud compute regions describe "${REGION}" --project="${PROJECT_ID}" --format="value(quotas[metric=NVIDIA_T4_GPUS].limit)" 2>/dev/null || echo "0")
            if [ "$GPU_QUOTA" = "0" ] || [ -z "$GPU_QUOTA" ]; then
                echo -e "${YELLOW}Notice: GPU quota is 0 in ${REGION}. Falling back to high-CPU e2-standard-8 VM.${RESET}"
                OLLAMA_ARGS+=(--machine-type=e2-standard-8)
            else
                OLLAMA_ARGS+=(--machine-type=n1-standard-4 --accelerator="type=nvidia-tesla-t4,count=1" --maintenance-policy=TERMINATE)
            fi
        else
            OLLAMA_ARGS+=(--machine-type="${OLLAMA_MACHINE_TYPE}")
        fi

        gcloud compute instances create "${OLLAMA_ARGS[@]}"
    else
        echo "Ollama VM already exists. Ensuring it is running..."
        gcloud compute instances start "${OLLAMA_VM}" --zone="${ZONE}" --project="${PROJECT_ID}" >/dev/null 2>&1 || true
    fi
else
    echo -e "\n${BOLD}[3/7] Skipping VM creation (--skip-vms flag set)...${RESET}"
fi

# 6. Artifact Registry Repository
echo -e "\n${BOLD}[4/7] Setting up Artifact Registry Repository...${RESET}"
if ! gcloud artifacts repositories describe "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" >/dev/null 2>&1; then
    echo "Creating Artifact Registry repository: ${AR_REPO}..."
    gcloud artifacts repositories create "${AR_REPO}" \
        --repository-format=docker \
        --location="${REGION}" \
        --description="FlagAtlas Container Images" \
        --project="${PROJECT_ID}"
fi

IMAGE_BACKEND="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/flagatlas-backend:latest"
IMAGE_FRONTEND="${REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}/flagatlas-frontend:latest"

# 7. Build Containers with Cloud Build
echo -e "\n${BOLD}[5/7] Building and Submitting Container Images via Cloud Build...${RESET}"
echo "Building backend container image: ${IMAGE_BACKEND}..."
gcloud builds submit "${ROOT_DIR}" \
    --config=- \
    --project="${PROJECT_ID}" <<EOF
steps:
- name: 'gcr.io/cloud-builders/docker'
  args: ['build', '-t', '${IMAGE_BACKEND}', '-f', 'backend/Dockerfile', '.']
images:
- '${IMAGE_BACKEND}'
EOF

echo "Building frontend container image: ${IMAGE_FRONTEND}..."
gcloud builds submit "${ROOT_DIR}/frontend" \
    --config=- \
    --project="${PROJECT_ID}" <<EOF
steps:
- name: 'gcr.io/cloud-builders/docker'
  args: ['build', '-t', '${IMAGE_FRONTEND}', '-f', 'Dockerfile', '.']
images:
- '${IMAGE_FRONTEND}'
EOF

# 8. Deploy Backend to Cloud Run
echo -e "\n${BOLD}[6/7] Deploying Backend Control Plane to Cloud Run...${RESET}"
JWT_SECRET=$(openssl rand -hex 32)

gcloud run deploy flagatlas-backend \
    --image="${IMAGE_BACKEND}" \
    --region="${REGION}" \
    --platform=managed \
    --vpc-connector="${CONNECTOR_NAME}" \
    --vpc-egress=private-ranges-only \
    --cpu=1 \
    --memory=1Gi \
    --min-instances=0 \
    --max-instances=2 \
    --allow-unauthenticated \
    --set-env-vars="FLAGATLAS_ENV=production,PORT=8080,FLAGSMITH_URL=http://${FLAGSMITH_INTERNAL_IP}:8000,OLLAMA_BASE_URL=http://${OLLAMA_INTERNAL_IP}:11434,OLLAMA_MODEL=${OLLAMA_MODEL},FLAGATLAS_SANDBOX_ALLOWLIST=127.0.0.1,localhost,${FLAGSMITH_INTERNAL_IP},FLAGATLAS_ALLOWED_HOSTS=${FLAGSMITH_INTERNAL_IP},${OLLAMA_INTERNAL_IP},FLAGATLAS_JWT_SECRET=${JWT_SECRET}" \
    --project="${PROJECT_ID}"

BACKEND_URL=$(gcloud run services describe flagatlas-backend --region="${REGION}" --project="${PROJECT_ID}" --format="value(status.url)")
echo -e "Backend deployed successfully: ${GREEN}${BACKEND_URL}${RESET}"

# 9. Deploy Frontend to Cloud Run
echo -e "\n${BOLD}[7/7] Deploying Frontend Web UI to Cloud Run...${RESET}"
gcloud run deploy flagatlas-frontend \
    --image="${IMAGE_FRONTEND}" \
    --region="${REGION}" \
    --platform=managed \
    --cpu=1 \
    --memory=512Mi \
    --min-instances=0 \
    --max-instances=2 \
    --allow-unauthenticated \
    --set-env-vars="PORT=8080,BACKEND_URL=${BACKEND_URL}" \
    --project="${PROJECT_ID}"

FRONTEND_URL=$(gcloud run services describe flagatlas-frontend --region="${REGION}" --project="${PROJECT_ID}" --format="value(status.url)")

echo ""
echo -e "${BOLD}${GREEN}====================================================================${RESET}"
echo -e "${BOLD}${GREEN}   DEPLOYMENT COMPLETE - FLAGATLAS IS LIVE                          ${RESET}"
echo -e "${BOLD}${GREEN}====================================================================${RESET}"
echo -e "${BOLD}Frontend Web UI (Public):${RESET} ${CYAN}${BOLD}${FRONTEND_URL}${RESET}"
echo -e "${BOLD}Backend API Docs (Swagger):${RESET} ${CYAN}${BACKEND_URL}/docs${RESET}"
echo -e "${BOLD}Backend Health Probe:${RESET}       ${CYAN}${BACKEND_URL}/health${RESET}"
echo ""
echo -e "${BOLD}Post-Deployment Quick Verification:${RESET}"
echo -e "  1. Test API health:  curl -s -f ${BACKEND_URL}/health"
echo -e "  2. Test Web UI:      curl -s -I ${FRONTEND_URL}/"
echo ""
echo -e "${YELLOW}${BOLD}To Teardown all resources and prevent billing:${RESET}"
echo -e "  Run: ${BOLD}./deploy/teardown.sh --project-id ${PROJECT_ID}${RESET}"
echo -e "${BOLD}${GREEN}====================================================================${RESET}"
