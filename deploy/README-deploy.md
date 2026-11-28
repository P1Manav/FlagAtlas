# FlagAtlas - Google Cloud Deployment Guide

This guide details the deployment of **FlagAtlas** (Control Plane for self-hosted Flagsmith) to Google Cloud Platform within promotional credit budgets (~INR 29,000 balance).

---

## 1. Architecture Overview

```mermaid
flowchart TD
    subgraph Internet["Public Ingress"]
        Judges["Judges / Evaluators Browser"]
    end

    subgraph GCP["Google Cloud (Region: asia-south1 / Mumbai)"]
        subgraph CloudRun["Cloud Run (Serverless, Auto-Scaling)"]
            Frontend["flagatlas-frontend\n(Nginx + React SPA)\nPublic HTTPS"]
            Backend["flagatlas-backend\n(FastAPI Control Plane + Action Service)"]
        end

        subgraph VPC["Custom VPC: flagatlas-vpc (10.10.0.0/16)"]
            VPCConnector["Serverless VPC Access Connector\n(10.10.1.0/28)"]

            subgraph Subnet["Subnet: flagatlas-subnet-mumbai (10.10.0.0/24)"]
                FlagsmithVM["Compute Engine: flagatlas-flagsmith-vm\n(e2-medium, 10.10.0.10)\nSelf-Hosted Flagsmith + Postgres 15"]
                OllamaVM["Compute Engine: flagatlas-ollama-vm\n(e2-standard-8, 10.10.0.20)\nOllama (qwen2.5:7b) + 2h Idle Shutdown"]
            end
        end
    end

    Judges -->|HTTPS| Frontend
    Frontend -->|Reverse Proxy /api/| Backend
    Backend -->|Internal Egress| VPCConnector
    VPCConnector -->|Port 8000| FlagsmithVM
    VPCConnector -->|Port 11434| OllamaVM
```

### Security & Privacy Perimeter
1. **Zero External Access to AI & Flagsmith Ports**: Ports `11434` (Ollama) and `8000` (Flagsmith) have **no public IPs** and are blocked from the internet. They communicate strictly within `10.10.0.0/16` via internal VPC networking.
2. **Action Service Gate**: The only service permitted to mutate Flagsmith is `flagatlas-backend` via the approval-gated Action Service.
3. **Zero Paid LLM APIs**: All AI inference runs locally on the internal Ollama VM or falls back to the deterministic AST template engine when stopped.

---

## 2. Transparent Cost & Credit Safety Breakdown

All estimates are based on **Google Cloud `asia-south1` (Mumbai)** pricing:

| Resource | Machine Spec | Hourly Cost | Estimated 14-Day Hackathon Spend |
| :--- | :--- | :--- | :--- |
| **Cloud Run (Frontend & Backend)** | 1 vCPU, 512MB-1GB, on-demand (min 0) | $0.00 idle (pay per request) | ~INR 200 total |
| **Flagsmith VM** | `e2-medium` (2 vCPU, 4GB RAM, 30GB pd-balanced) | ~$0.034 / hr | ~INR 75 / day (~INR 1,050 total) |
| **Ollama CPU VM (Default)** | `e2-standard-8` (8 vCPU, 32GB RAM, 60GB pd-balanced) | ~$0.301 / hr | ~INR 25 / hr active (~INR 1,200 with auto-stop) |
| **Serverless VPC Connector** | `e2-micro` (2 instances, min 2) | ~$0.020 / hr | ~INR 40 / day (~INR 560 total) |
| **Disks & Daily Snapshots** | 90GB pd-balanced storage | - | ~INR 20 / day (~INR 280 total) |
| **TOTAL ESTIMATED 14-DAY SPEND** | | | **~INR 2,500 - 3,500** |

> [!NOTE]
> **Promotional Credits Balance**: ~INR 29,000.  
> The estimated total spend uses **less than 12%** of available credits.

### Built-In Cost Safety Guards
1. **Automated 2-Hour Idle Shutdown**: `deploy/scripts/ollama-startup.sh` installs a cron monitor (`/usr/local/bin/flagatlas-idle-shutdown.sh`) that shuts down the Ollama VM if no inference requests or SSH logins occur for 120 minutes.
2. **Cloud Run Scales to Zero**: When judges are not interacting with the web app, Cloud Run frontend and backend scale to 0 running container instances ($0.00 compute).
3. **Zero GPU Idle Billing**: The default deployment uses a cost-effective CPU VM (`e2-standard-8`). If an NVIDIA GPU is selected (`--with-gpu`), it requires explicit confirmation.

---

## 3. Mandatory Budget Alert Setup

Set up budget alerts before starting to safeguard promotional credits.

### Option A: Via `gcloud` CLI
```bash
# Replace BILLING_ACCOUNT_ID with your 18-character billing account ID
# (Find it with: gcloud billing accounts list)

# 1. Alert at INR 3,000 (Early Warning)
gcloud billing budgets create \
  --billing-account="BILLING_ACCOUNT_ID" \
  --display-name="FlagAtlas Early Warning (INR 3,000)" \
  --budget-amount="3000INR" \
  --threshold-rule="percent=0.8" \
  --threshold-rule="percent=1.0"

# 2. Alert at INR 10,000 (Hard Safety Ceiling)
gcloud billing budgets create \
  --billing-account="BILLING_ACCOUNT_ID" \
  --display-name="FlagAtlas Hard Ceiling (INR 10,000)" \
  --budget-amount="10000INR" \
  --threshold-rule="percent=0.9" \
  --threshold-rule="percent=1.0"
```

### Option B: Via Google Cloud Console UI
1. Navigate to: **Billing** -> **Budgets & alerts** in Google Cloud Console.
2. Click **Create budget**.
3. In **Scope**, select your project.
4. In **Amount**, select **Specified amount** and enter `3000` (Currency: INR).
5. In **Actions**, set alert thresholds at `50%`, `80%`, and `100%`, and check **Email alerts to billing admins**.
6. Repeat for an alert at `10000` INR.

---

## 4. Prerequisites

1. Google Cloud CLI (`gcloud`) installed and authenticated:
   ```bash
   gcloud auth login
   gcloud auth application-default login
   ```
2. A Google Cloud project with billing linked:
   ```bash
   gcloud config set project YOUR_PROJECT_ID
   ```

---

## 5. Deployment Instructions

### Linux / macOS / Google Cloud Shell
```bash
# 1. Grant execute permissions
chmod +x deploy/deploy.sh deploy/teardown.sh deploy/scripts/*.sh

# 2. Run automated idempotent deployment
./deploy/deploy.sh --project-id YOUR_PROJECT_ID
```

### Windows (PowerShell)
```powershell
# Run automated idempotent deployment
.\deploy\deploy.ps1 -ProjectId YOUR_PROJECT_ID
```

### Deployment Parameters & Flags
- `--project-id <ID>`: Target Google Cloud Project ID.
- `--region <REGION>`: Target region (default: `asia-south1`).
- `--zone <ZONE>`: Target zone (default: `asia-south1-a`).
- `--model <MODEL>`: Ollama model to pull (default: `qwen2.5:7b`).
- `--with-gpu`: Spin up Ollama VM with an NVIDIA T4/L4 GPU (requires GPU quota and prints hourly cost confirmation).
- `--skip-vms`: Deploy only Cloud Run containers without provisioning VMs.

---

## 6. Post-Deployment Verification Checklist

Once `deploy.sh` outputs the live URLs:

1. **Verify Backend Health**:
   ```bash
   curl -s -f https://<BACKEND_URL>/health
   # Expected output: {"status":"ok","app":"FlagAtlas Control Plane","version":"1.0.0"}
   ```

2. **Verify Frontend UI in Browser**:
   - Open `https://<FRONTEND_URL>/`
   - Check all 14 views render: Inventory, Timeline, Leak Radar, Flow Routes, Attack Surface, Constellation, Experiment Guard, Targeting, Access Graph, Policy Board, Incidents, AI Copilot, Start Here, Preview & Lab.
   - Open browser DevTools (F12) to confirm zero JavaScript errors or unhandled exceptions.

3. **Verify AI Copilot**:
   - Navigate to **AI Copilot**.
   - With Ollama running, verify answer includes `Model: qwen2.5:7b`.
   - When Ollama is stopped or idling, verify answer renders with `Mode: Deterministic Template Engine (Demo Output - Zero AI Dependency)`.

4. **Verify Action Service Approval Flow**:
   - Navigate to **Lab & Gatekeeper** or **Inventory**.
   - Request a toggle change (e.g. `dark_mode_ui`).
   - Confirm the request enters the approval gate, requires explicit review, executes via Action Service, and records a hash-chained entry to the SHA-256 ledger.

---

## 7. Teardown & Cost Elimination (Single Command)

To destroy all deployed resources after judging and ensure zero ongoing charges:

### Linux / macOS / Cloud Shell
```bash
./deploy/teardown.sh --project-id YOUR_PROJECT_ID -y
```

### Windows (PowerShell)
```powershell
.\deploy\teardown.ps1 -ProjectId YOUR_PROJECT_ID -Force
```

This immediately deletes Cloud Run services, Compute Engine VMs, persistent disks, VPC connectors, firewall rules, and container repositories.
