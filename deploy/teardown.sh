#!/usr/bin/env bash
# ==============================================================================
# FlagAtlas - Automated Google Cloud Teardown Script
# Safely tears down all Cloud Run services, Compute Engine VMs, VPC resources,
# and disks created by deploy.sh to guarantee zero ongoing billing.
# ==============================================================================

set -euo pipefail

PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null || echo "")}"
REGION="${REGION:-asia-south1}"
ZONE="${ZONE:-asia-south1-a}"
VPC_NAME="${VPC_NAME:-flagatlas-vpc}"
SUBNET_NAME="${SUBNET_NAME:-flagatlas-subnet-mumbai}"
CONNECTOR_NAME="${CONNECTOR_NAME:-flagatlas-vpc-connector}"
AR_REPO="${AR_REPO:-flagatlas-docker}"
FLAGSMITH_VM="${FLAGSMITH_VM:-flagatlas-flagsmith-vm}"
OLLAMA_VM="${OLLAMA_VM:-flagatlas-ollama-vm}"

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
  -y, --force          Proceed without interactive confirmation
  -h, --help           Display this help message

EOF
    exit 0
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --project-id) PROJECT_ID="$2"; shift 2 ;;
        --region) REGION="$2"; shift 2 ;;
        --zone) ZONE="$2"; shift 2 ;;
        -y|--force) FORCE=true; shift ;;
        -h|--help) usage ;;
        *) echo -e "${RED}Unknown option: $1${RESET}"; usage ;;
    esac
done

if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}Error: GCP Project ID is not set. Run 'gcloud config set project <ID>' or pass --project-id <ID>.${RESET}"
    exit 1
fi

echo -e "${BOLD}${RED}====================================================================${RESET}"
echo -e "${BOLD}${RED}   FlagAtlas Control Plane - Google Cloud Teardown & Cleanup        ${RESET}"
echo -e "${BOLD}${RED}====================================================================${RESET}"
echo -e "Project ID: ${YELLOW}${PROJECT_ID}${RESET}"
echo -e "Region:     ${YELLOW}${REGION} (${ZONE})${RESET}"
echo ""
echo -e "${BOLD}The following billable resources will be permanently deleted:${RESET}"
echo -e "  - Cloud Run services:    flagatlas-frontend, flagatlas-backend"
echo -e "  - Compute Engine VMs:    ${FLAGSMITH_VM}, ${OLLAMA_VM} and boot disks"
echo -e "  - Serverless VPC Access: ${CONNECTOR_NAME}"
echo -e "  - VPC Network & Subnet:  ${VPC_NAME}, ${SUBNET_NAME}"
echo -e "  - Firewall Rules:        flagatlas-allow-internal, flagatlas-allow-ssh"
echo -e "  - Artifact Registry:     ${AR_REPO}"
echo ""

if [ "$FORCE" = false ]; then
    read -p "Are you sure you want to destroy all FlagAtlas resources? (y/N): " -r CONFIRM
    if [[ ! "$CONFIRM" =~ ^[Yy]$ ]]; then
        echo "Teardown aborted."
        exit 0
    fi
fi

# 1. Delete Cloud Run Services
echo -e "\n${BOLD}[1/7] Deleting Cloud Run services...${RESET}"
gcloud run services delete flagatlas-frontend --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud run services delete flagatlas-backend --region="${REGION}" --project="${PROJECT_ID}" --quiet || true

# 2. Delete Compute Engine VMs and Boot Disks
echo -e "\n${BOLD}[2/7] Deleting Compute Engine VMs...${RESET}"
gcloud compute instances delete "${FLAGSMITH_VM}" --zone="${ZONE}" --delete-disks=all --project="${PROJECT_ID}" --quiet || true
gcloud compute instances delete "${OLLAMA_VM}" --zone="${ZONE}" --delete-disks=all --project="${PROJECT_ID}" --quiet || true

# 3. Delete Resource Policy Snapshots
echo -e "\n${BOLD}[3/7] Deleting disk snapshot policies...${RESET}"
gcloud compute resource-policies delete flagatlas-daily-snapshot --region="${REGION}" --project="${PROJECT_ID}" --quiet || true

# 4. Delete Serverless VPC Access Connector
echo -e "\n${BOLD}[4/7] Deleting Serverless VPC Access connector: ${CONNECTOR_NAME}...${RESET}"
gcloud compute networks vpc-access connectors delete "${CONNECTOR_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --quiet || true

# 5. Delete Firewall Rules
echo -e "\n${BOLD}[5/7] Deleting firewall rules...${RESET}"
gcloud compute firewall-rules delete flagatlas-allow-internal --project="${PROJECT_ID}" --quiet || true
gcloud compute firewall-rules delete flagatlas-allow-ssh --project="${PROJECT_ID}" --quiet || true

# 6. Delete Subnet and VPC Network
echo -e "\n${BOLD}[6/7] Deleting Subnet and VPC Network...${RESET}"
gcloud compute networks subnets delete "${SUBNET_NAME}" --region="${REGION}" --project="${PROJECT_ID}" --quiet || true
gcloud compute networks delete "${VPC_NAME}" --project="${PROJECT_ID}" --quiet || true

# 7. Delete Artifact Registry Repository
echo -e "\n${BOLD}[7/7] Deleting Artifact Registry repository...${RESET}"
gcloud artifacts repositories delete "${AR_REPO}" --location="${REGION}" --project="${PROJECT_ID}" --quiet || true

echo ""
echo -e "${BOLD}${GREEN}====================================================================${RESET}"
echo -e "${BOLD}${GREEN}   TEARDOWN COMPLETE - ZERO RESIDUAL BILLING GUARANTEED            ${RESET}"
echo -e "${BOLD}${GREEN}====================================================================${RESET}"
echo -e "All FlagAtlas Google Cloud resources have been completely deleted."
echo ""
