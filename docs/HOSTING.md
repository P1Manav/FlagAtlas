# FlagAtlas Free-Tier Hosting & Deployment Architecture

This guide details a production-ready, free-tier hosting architecture for FlagAtlas, complete with configuration variables, resource limits, and honest runtime prerequisites.

---

## 1. Hosting Architecture Overview

FlagAtlas is designed as a lightweight control plane. However, because it operates alongside self-hosted Flagsmith, a complete deployment consists of three tiers:

```
[ Developer / Reviewer Browser ]
              |
              v
[ Cloud Provider (Render / Railway / Fly.io) ]
  ├── FlagAtlas Web + API Container (FastAPI + Vite Static Assets)
  │     - Port: 8100 / 80
  │     - Database: SQLite (.runtime/flagatlas.db with WAL mode)
  │
  ├── Self-Hosted Flagsmith Core API
  │     - Port: 8000
  │     - Django / Gunicorn
  │
  └── PostgreSQL Database (Managed)
        - Port: 5432
        - Flagsmith feature state, identities, segments, and audit records
```

---

## 2. Honest Infrastructure Requirements

FlagAtlas requires access to Flagsmith and PostgreSQL:
1. **Self-Hosted Flagsmith**: FlagAtlas audits and visualizes Flagsmith feature states, segments, and identities. An operational Flagsmith instance (version 2.x or 3.x OSS) is required.
2. **PostgreSQL**: Flagsmith relies on PostgreSQL for persistent state. A small managed PostgreSQL instance (e.g., Neon free tier, Supabase free tier, or Railway PostgreSQL) satisfies Flagsmith's schema.
3. **Local AI / Ollama**: Ollama runs on local GPU/CPU hardware. In cloud-hosted free tiers where GPU is not available, FlagAtlas operates seamlessly in deterministic **Template Fallback Mode (BM25 Index)**, providing zero-cost, grounded answers with file:line citations without requiring cloud LLM API keys.

---

## 3. Recommended Free-Tier Hosting Plans

### Option A: Render.com (Free Tier)
- **FlagAtlas Control Plane**: Deploy as a Web Service from the Dockerfile (`deploy/Dockerfile.backend` with built frontend assets).
  - Plan: Free (512 MB RAM, 0.1 CPU).
  - Inactivity: Spins down after 15 minutes of inactivity; restarts on incoming HTTP request within 30-50s.
- **Flagsmith**: Deploy using Flagsmith's official Docker image `flagsmith/flagsmith:latest`.
- **Database**: External PostgreSQL (e.g. Neon.tech serverless PostgreSQL free tier: 0.5 GB storage).

### Option B: Railway.app (Hobby / Trial Tier)
- Deploy multi-container template (FlagAtlas + Flagsmith + PostgreSQL).
- Shared $5 credit per month covering ~500 hours of continuous execution with 512 MB memory limit.

### Option C: Fly.io (Free Allowance Tier)
- Deploy two machines in shared-cpu-1x (256 MB RAM each) in `iad` or `sin` regions.

---

## 4. Public Demo Mode (`FLAGATLAS_PUBLIC_DEMO=1`)

When hosting FlagAtlas as a public showcase or portfolio demo, set:

```env
FLAGATLAS_PUBLIC_DEMO=1
```

In Public Demo mode:
1. **Read-Only Enforcement**: All mutating endpoints return `HTTP 403 Forbidden` with detail `"public demo is read-only"`.
   - Action Service: `/api/actions/preview`, `/api/actions/approve`, `/api/actions/apply`, `/api/actions/undo`
   - Sandbox Lab: `/api/sandbox/run`, `/api/sandbox/postman`
   - Staging Toggle: `/api/preview/toggle`, `/api/preview/staging-toggle`
   - Policy Auto-Reverts: Background auto-reverts are disabled to prevent state divergence.
2. **UI Indicator**: A prominent amber banner is displayed across the top of the interface informing visitors that the instance is in read-only demonstration mode.
3. **Data Integrity**: Feature flag states, flow topology, and ledger history are served from seeded snapshots.

---

## 5. Complete Environment Variables Reference

Configure the following variables in your hosting provider's dashboard:

| Variable | Description | Recommended Production Value |
|---|---|---|
| `FLAGATLAS_ENV` | Environment identifier | `prod` |
| `FLAGATLAS_PUBLIC_DEMO` | Read-only public demo gate | `1` (for public demos) or `0` |
| `FLAGATLAS_ALLOWED_HOSTS` | Hostnames permitted to query control plane | `flagatlas.onrender.com,localhost` |
| `FLAGATLAS_CORS_ORIGINS` | Permitted browser origins | `https://flagatlas.onrender.com` |
| `FLAGATLAS_ADMIN_USERNAME` | Administrator login username | `admin` |
| `FLAGATLAS_ADMIN_PASSWORD_HASH` | Bcrypt password hash for admin user | Generated via `scripts/make_admin_hash.py` |
| `FLAGATLAS_JWT_SECRET` | 256-bit cryptographically random JWT secret | Random hex string (`openssl rand -hex 32`) |
| `FLAGATLAS_DB_PATH` | Path to persistent SQLite ledger database | `.runtime/flagatlas.db` |
| `FLAGSMITH_URL` | Base URL of the Flagsmith API | `https://flagsmith-api.yourdomain.com` |
| `FLAGSMITH_WEBHOOK_SECRET` | Shared HMAC secret for Flagsmith webhook verification | Strong unique string |
| `FLAGSMITH_MASTER_API_KEY` | Flagsmith Admin Master API Key | Key from Flagsmith Admin Settings |
| `FLAGSMITH_DEV_ENV_KEY` | Client environment key for development | Key from Flagsmith project |
| `FLAGSMITH_PROD_ENV_KEY` | Client environment key for production | Key from Flagsmith project |
| `FLAGSMITH_PROD_SERVER_KEY` | Server-side environment key for production | Key from Flagsmith project |
| `OLLAMA_BASE_URL` | Local AI endpoint | `http://127.0.0.1:11434` |
| `OLLAMA_MODEL` | Local LLM model identifier | `qwen2.5:7b-instruct-q4_K_M` (fallback: `llama3.2:3b`) |

---

## 6. Pre-Flight Verification Checklist

Before opening public access:
1. Ensure `FLAGATLAS_ADMIN_PASSWORD_HASH` is set using a high-cost bcrypt digest.
2. Ensure `FLAGATLAS_JWT_SECRET` is unique and not using placeholder defaults.
3. Ensure `FLAGSMITH_WEBHOOK_SECRET` is configured on both FlagAtlas and the Flagsmith webhook integration.
4. If public demo mode is desired, verify that `FLAGATLAS_PUBLIC_DEMO=1` is active and mutating requests return HTTP 403.
