# FlagAtlas Build & Verification Progress

## Milestone Summary

| Milestone | Scope | Status | Verification |
|---|---|---|---|
| **M1** | Foundation, Live Flagsmith OSS, `docs/API_NOTES.md`, Seed & `demo-shop` | **COMPLETE (Pending M1 Commit)** | Live native localhost verification + `demo-shop` unit tests + E2E infra & setup gate |
| **E2E** | Opaque-box E2E suite (`e2e/`, Tiers 1–4, 261 collected items) | **READY** | `TEST_READY.md` published; `27/27` infra self-tests passing |
| **M2** | FlagAtlas Core Backend (`collector`, `ledger`, `scanner`, `analyzers`, `policy`, `actions`, `ai`) | **PLANNED** | — |
| **M3** | P0 Dashboard (`frontend/` Features 1–7), `docs/DEMO_SCRIPT.md`, P0 Gate | **PLANNED** | — |
| **M4** | P1 Features (8–13) | **PLANNED** | — |
| **M5** | P2 Features (14–16), Final Docs & Whole-Project Audit | **PLANNED** | — |

---

## M1 Deliverables Completed

1. **Git Hygiene, Environment & Packaging (`F0.1`):**
   - `.gitignore` excludes `/flagsmith/`, `/.runtime/`, `/.venv/`, `.env`, `__pycache__/`, `*.py[cod]`, and local DB/log files.
   - `.env.example` documents all required localhost configuration keys with zero real secrets.
   - `.venv/` (Python 3.11.9 via `uv`) installed with pinned dependencies documented in `docs/THIRD_PARTY.md`.
   - `policies/denylist.txt` and `policies/default.yaml` authored (covering `"B needs A"` `promo_discount_engine -> new_checkout_flow`, no `debug_mode` in `production` with loop-protected `auto_revert: true`, payment flag approvals, UI-hidden/API-open guard, secret/PII leak prohibition, denylist, and owner checks).

2. **Docker Compose vs Native Local Runtime Disclosure (R1 / Follow-up #2):**
   - `docker-compose.yml` is authored with `postgres:15.5-alpine`, the official `docker.flagsmith.com/flagsmith/flagsmith:latest` image, `flagsmith-task-processor`, and `SSRF_ALLOWED_HOSTS` (`localhost,127.0.0.1,flagatlas-backend`).
   - **Important Environment Note:** `docker-compose.yml` could **not** be executed locally on this Windows machine because Docker / WSL2 is not installed. All live M1 verification (PostgreSQL, Flagsmith OSS API, seeding, webhook signature tests, and `demo-shop`) ran against the native localhost stack via `scripts/start_local.ps1` using `d:\Projects\FlagAtlas\.runtime\` for PGDATA, PIDs, and logs and `PYTHONDONTWRITEBYTECODE=1` / `python -B`.
   - **Flagsmith UI (`:8080`) Isolation Note:** `flagsmith/` is strictly read-only. In native Windows mode, `flagsmith/api` has `SERVE_FE_ASSETS=False` (no Docker-built webpack assets) and running `flagsmith/frontend` via `rspack serve` triggers `CopyStaticPlugin` (writing into `flagsmith/frontend/public/static/`). Therefore `scripts/start_local.ps1` intentionally launches Flagsmith API (`127.0.0.1:8000`) read-only without mutating `flagsmith/` for `:8080`, whereas `docker-compose.yml` serves both API and pre-built UI on `:8000`.

3. **Flagsmith Live OSS Verification & `docs/API_NOTES.md` (`F0.2`):**
   - Verified Flagsmith OSS (`2.295.2`) endpoints, `Token` vs `Api-Key` vs `X-Environment-Key` (`client` vs `ser.` server keys), OSS caps (`MAX_PROJECTS_IN_FREE_PLAN=1`, `audit/` empty, no RBAC/workflows), `SSRF_ALLOWED_HOSTS` webhook requirement, and live `X-Flagsmith-Signature` HMAC-SHA256 verification.

4. **Seed Script & FlagAtlas Self-Flags (`F0.3`):**
   - `scripts/seed.py` idempotently provisions:
     - `DemoShop Org` -> `DemoShop` (`development`, `staging`, `production`), 20 flags (owned + ownerless, multivariate, `is_server_key_only`, synthetic fake Stripe secret leak, fake PII leak, denylist codename, stale flags, migration flag), `promo_discount_engine -> new_checkout_flow` dependency, 3 segments (including `sensitive_demographic_targeting`), 8 synthetic identities, and environment webhooks.
     - `FlagAtlas Control Org` -> `FlagAtlas Self-Flags` (`production`), 10 module switches (`flagatlas_*`).

5. **`demo-shop` Target Application (`F0.4`):**
   - FastAPI + Jinja2 app on `127.0.0.1:8200` with `/health`, `/`, `/login` (form + JSON), `/logout`, `/products`, `/checkout/old`, `/checkout/new`, `/payment` (form + JSON with `amount > 0` validation), `/admin`, `/api/admin/stats` & `/admin/stats` (deliberate UI-hidden/API-open flaw), `/api/flags/client`, `/api/errors/recent`, and `/api/simulate-error`.
   - Unit tests in `demo-shop/tests/test_demo_shop.py` verify routes, flag evaluations, login/payment form+JSON contracts, and intentional security flaws.
