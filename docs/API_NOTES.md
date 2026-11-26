# Flagsmith Self-Hosted OSS API Notes (Live-Verified)

Verified live against self-hosted Flagsmith OSS (`2.295.2`, `is_enterprise: false`, `is_saas: false`) running on `http://127.0.0.1:8000` with PostgreSQL `17.2` and `TASK_RUN_METHOD=SEPARATE_THREAD`.

---

## 1. Authentication Methods & Quirks

| Method | Header / Body | Scope & Behaviour |
|---|---|---|
| **User Token** | `Authorization: Token <key>` | Obtained via `POST /api/v1/auth/login/` (`{"email", "password"}`) or `POST /api/v1/auth/users/` (`{"email", "password", "first_name", "last_name"}`, no `re_password`). Required for `organisations/{id}/master-api-keys/`. **Quirk:** Creating a feature with User Token auto-adds the user to `owners`. |
| **Master API Key** | `Authorization: Api-Key <key>` | Org-level admin key (`is_admin: true`). Required by FlagAtlas Collector & Action Service for Admin API reads/writes. Creating a feature with `Api-Key` while omitting `owners` produces genuinely ownerless flags (`owners: []`). **Rejected (`401`)** on `/api/v1/organisations/{id}/master-api-keys/` (`ExcludeMasterAPIKeyAuthenticationMixin`). |
| **SDK Client Key** | `X-Environment-Key: <env_api_key>` | Environment client key (e.g. `SMNcHChjiPEGhW6YiGgGCz`). **Automatically excludes** flags with `is_server_key_only: true` (observed: 13 flags returned vs 20 total). |
| **SDK Server Key** | `X-Environment-Key: ser.<...>` | Environment server key (`POST /api/v1/environments/{api_key}/api-keys/`). Returns **all 20 flags**, including `is_server_key_only: true` flags (`admin_api_guard`, `credit_check_gate`, `fraud_scoring_strict`, `legacy_xml_invoice_export`, `order_ledger_v2_migration`, `payment_auth_required`, `rate_limit_rpm`). |

---

## 2. Live-Verified Endpoints

### Health & Version
- `GET /version/` -> `200 OK`:
  Returns `is_enterprise: false`, `is_saas: false`, `self_hosted_data: {"has_users": true, "has_logins": true}`, etc.

### Users & Auth
- `POST /api/v1/auth/users/` (`ALLOW_REGISTRATION_WITHOUT_INVITE=True`)
  - Body: `{"email": "...", "password": "...", "first_name": "...", "last_name": "..."}` (no `re_password`).
  - `201 Created`: returns user object + `"key"` (DRF User Token).
  - Duplicate email -> `400 Bad Request`: `{"email":["Email already exists. Please log in."]}`.
- `POST /api/v1/auth/login/` (throttled at `20/min`)
  - Body: `{"email": "...", "password": "..."}` -> `200 OK`: `{"key": "<token>"}`.
- `GET /api/v1/auth/users/me/` (`Token` auth)
  - `200 OK`: fields `id, email, first_name, last_name, sign_up_type, auth_type, is_superuser, date_joined, uuid, pylon_email_signature, onboarding`.

### Organisations & Master API Keys
- `GET /api/v1/organisations/` (`Token` auth) -> `200 OK` paginated `{count, results}` (note: duplicate org names are permitted by Flagsmith, so callers must match by `name` before `POST`).
- `POST /api/v1/organisations/` (`Token` auth) -> `{"name": "..."}` -> `201 Created`.
- `GET /api/v1/organisations/{org_id}/master-api-keys/` (`Token` auth ONLY; `Api-Key` returns `401 {"detail":"Authentication credentials were not provided."}`)
  - `200 OK` paginated `{count, results}`. Item fields: `['id', 'prefix', 'created', 'name', 'revoked', 'expiry_date', 'is_admin', 'has_expired', 'created_by']`. Note: plaintext `key` is **omitted** on `GET`.
- `POST /api/v1/organisations/{org_id}/master-api-keys/` (`Token` auth)
  - Body: `{"name": "...", "is_admin": true}` (OSS rejects `is_admin: false` because RBAC is Enterprise-only).
  - `201 Created`: returns plaintext `"key"` **only once at creation time**.
- `DELETE /api/v1/organisations/{org_id}/master-api-keys/{prefix}/` (`Token` auth, lookup field is `prefix`, not `id`).

### Projects & OSS Cap
- `GET /api/v1/projects/?organisation={org_id}` -> `200 OK` raw JSON array `[]` (unpaginated).
- `POST /api/v1/projects/` -> `{"name": "...", "organisation": <org_id>}` -> `201 Created`.
  - **OSS Cap Verified:** Creating a 2nd project in the same org returns `403 Forbidden`: `{"detail":"You do not have permission to perform this action."}` (`MAX_PROJECTS_IN_FREE_PLAN = 1`).
  - **No Auto-Environments:** Project creation creates **0** environments; environments must be created explicitly.

### Environments & Server API Keys
- `GET /api/v1/environments/?project={project_id}` -> `200 OK` paginated `['count', 'next', 'previous', 'results']`.
- `GET /api/v1/projects/{project_id}/environments/` -> `200 OK` raw JSON array `[]`.
- `POST /api/v1/environments/` -> `{"name": "...", "project": <id>, "allow_client_traits": true}` -> `201 Created`.
- `GET /api/v1/environments/{api_key}/` & `PATCH /api/v1/environments/{api_key}/` -> lookup field is `api_key`, NOT integer `id`.
- `GET /api/v1/environments/{api_key}/api-keys/` -> `200 OK` raw JSON array `[]`. Plaintext `key` (`ser.<...>`) IS returned in both `GET` and `POST`.
- `POST /api/v1/environments/{api_key}/api-keys/` -> `{"name": "..."}` -> `201 Created`.

### Tags, Features, FeatureStates & Dependencies
- `GET/POST /api/v1/projects/{project_id}/tags/` -> paginated `{count, results}`; `POST` body `{"label", "color", "description"}`.
- `GET /api/v1/projects/{project_id}/features/?environment={env_id}&page_size=999` -> paginated `{count, results}` embedding `environment_feature_state`.
- `POST /api/v1/projects/{project_id}/features/`
  - Supports `STANDARD` and `MULTIVARIATE` (`multivariate_options` uses `"type": "unicode"`, `"string_value"`, `"default_percentage_allocation"`).
  - **Owner Quirk Verified:** Creating with `Api-Key` and omitting `owners` yielded `owners: []`; creating with `"owners": [<user_id>]` yielded `owners: [{'email': '...', ...}]`.
- `GET /api/v1/environments/{api_key}/featurestates/?feature={feature_id}` -> list of matching featurestates.
- `PATCH /api/v1/environments/{api_key}/featurestates/{fs_id}/`
  - **Primitive Value Format:** Accepts `{"enabled": bool, "feature_state_value": <primitive str|int|bool|null>}` -> `200 OK`.
- `GET /api/v1/environments/{api_key}/features/{feature_id}/dependencies/`
  - **Verified Response Schema:** `200 OK` `{"results": [{"feature": {"id": 7, "name": "promo_discount_engine"}, "prerequisite": {"id": 6, "name": "new_checkout_flow"}, "segment": {...}}]}`. Note the key is `"prerequisite": {"id": ...}`, NOT `"prerequisite_feature"`.
- `POST /api/v1/environments/{api_key}/features/{feature_id}/dependencies/{prerequisite_id}/` -> `201 Created` (1-hop limit; duplicate returns `400 {"code":"dependency_exists", ...}`).

### Segments & Segment Overrides
- `GET/POST /api/v1/projects/{project_id}/segments/` -> paginated `{count, results}`.
- `GET /api/v1/features/feature-segments/?environment={env_id}&feature={feature_id}` -> paginated `{count, results}`.
- `POST /api/v1/environments/{api_key}/features/{feature_id}/create-segment-override/`
  - **Nested Dict Value Quirk:** `feature_state_value` MUST be a nested object such as `{"string_value": "vip_30_off"}` (unlike `PATCH .../featurestates/{id}/` which takes a primitive), alongside `"enabled": bool` and `"feature_segment": {"segment": <segment_id>, "priority": 0}`.

### Identities (Admin & SDK)
- `GET /api/v1/environments/{api_key}/identities/` (`Token` or `Api-Key` auth) -> `200 OK` paginated `{count, results}` (verified `count: 8`).
- `POST /api/v1/identities/` (`X-Environment-Key` SDK auth) -> `{"identifier": "...", "traits": [{"trait_key": "...", "trait_value": ...}]}` -> `200 OK` (idempotent upsert).
- `GET /api/v1/identities/?identifier=user_alice_vip` (`X-Environment-Key` SDK auth) -> `200 OK` evaluating segment overrides (`vip_pricing_override`: `enabled=true`, `feature_state_value="vip_30_off"`).

### Audit Logs (OSS Limitation Verified)
- `GET /api/v1/audit/` -> `200 OK`: `{"count":0,"next":null,"previous":null,"results":[]}`
- `GET /api/v1/organisations/{org_id}/audit/` -> `200 OK`: `{"count":0,"next":null,"previous":null,"results":[]}`
- OSS Flagsmith does **not** populate enterprise audit logs; FlagAtlas's own collector + hash-chained SQLite ledger provides full change history.

---

## 3. Environment Webhooks & Live Signature Verification

- `GET/POST /api/v1/environments/{api_key}/webhooks/` (`Token` or `Api-Key` auth, unpaginated list `[]`).
  - Body: `{"url": "http://127.0.0.1:8100/api/webhooks/flagsmith", "enabled": true, "secret": "<secret>"}` -> `201 Created`.
  - **SSRF Requirement:** `SSRF_ALLOWED_HOSTS=localhost,127.0.0.1` (and `flagatlas-backend` in Docker) MUST be set in Flagsmith's environment; otherwise localhost/RFC1918 webhook URLs are rejected with `400`.
- **Signature Verification Formula (Live-Verified):**
  - Header: `X-Flagsmith-Signature`
  - Formula: `hmac.new(secret.encode("utf-8"), raw_request_body_bytes, hashlib.sha256).hexdigest()`
  - Flagsmith serializes `json.dumps(data, sort_keys=True, cls=DjangoJSONEncoder)` (standard `(", ", ": ")` spacing) and transmits those exact bytes as the HTTP POST body. Verified `hmac.compare_digest` returned `True` against a live Flagsmith `FLAG_UPDATED` webhook delivery.
- **Observed Live `FLAG_UPDATED` Webhook Payload** (captured on `PATCH /api/v1/environments/{dev_key}/featurestates/{id}/`):
  ```json
  {
    "data": {
      "changed_by": "flagatlas-collector",
      "new_state": {
        "enabled": false,
        "environment": {"id": 1, "name": "development"},
        "feature": {
          "created_date": "2026-11-26T19:18:47.032098Z",
          "default_enabled": true,
          "description": "Benign UI palette toggle for DemoShop storefront and Component Preview.",
          "id": 20,
          "initial_value": "slate",
          "name": "dark_mode_ui",
          "project": {"id": 1, "name": "DemoShop"},
          "type": "STANDARD"
        },
        "feature_segment": null,
        "feature_state_value": "slate",
        "identity": null,
        "identity_identifier": null,
        "multivariate_feature_state_values": []
      },
      "previous_state": {
        "enabled": true,
        "environment": {"id": 1, "name": "development"},
        "feature": {
          "created_date": "2026-11-26T19:18:47.032098Z",
          "default_enabled": true,
          "description": "Benign UI palette toggle for DemoShop storefront and Component Preview.",
          "id": 20,
          "initial_value": "slate",
          "name": "dark_mode_ui",
          "project": {"id": 1, "name": "DemoShop"},
          "type": "STANDARD"
        },
        "feature_segment": null,
        "feature_state_value": "slate",
        "identity": null,
        "identity_identifier": null,
        "multivariate_feature_state_values": []
      },
      "timestamp": "2026-11-26T19:20:20.247373Z"
    },
    "event_type": "FLAG_UPDATED"
  }
  ```
