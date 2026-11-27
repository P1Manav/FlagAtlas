# FlagAtlas Generic Incident Ingestion Guide

FlagAtlas correlates application error surges with Flagsmith feature flag modifications and policy enforcements using AST callgraph static matching and temporal proximity.

Any backend application or microservice can report errors directly to FlagAtlas via the generic HTTP ingest endpoint.

---

## 1. Ingestion Endpoint

- **Method**: `POST`
- **Path**: `/api/incidents/ingest`
- **Content-Type**: `application/json`
- **Max Payload Size**: 64 KB

### Authentication Headers

Ingestion requests must provide one of the following authentication mechanisms:

1. **Bearer Token**:
   ```http
   Authorization: Bearer <FLAGATLAS_JWT_OR_SERVICE_TOKEN>
   ```
2. **Dedicated Ingest Key Header**:
   ```http
   X-FlagAtlas-Ingest-Key: <FLAGATLAS_INGEST_KEY>
   ```

*(In local development environments targeting `localhost` / `127.0.0.1`, requests are permitted under `localhost_dev` identity).*

---

## 2. Request Schema

```json
{
  "service": "demo-shop",
  "endpoint": "/payment",
  "status_code": 500,
  "message": "PaymentGatewayTimeout: Stripe upstream unreachable",
  "timestamp": "2026-11-28T12:00:00Z",
  "environment": "production"
}
```

### Field Specifications & Validation Constraints

| Field | Type | Required | Constraints | Description |
|---|---|---|---|---|
| `service` | string | Yes | 1 – 128 chars | Identifier of reporting microservice or app |
| `endpoint` | string | Yes | 1 – 512 chars | HTTP route path where failure occurred (e.g. `/payment`) |
| `status_code` | integer | No | 100 – 599 (default: 500) | HTTP status code associated with the error |
| `message` | string | Yes | 1 – 4096 chars | Error description, exception name, or log summary |
| `timestamp` | string | No | ISO 8601 (max 64 chars) | UTC event time (defaults to server receipt time) |
| `environment` | string | No | max 64 chars (default: `production`) | Deployment environment (`production`, `staging`, `development`) |

---

## 3. Python / FastAPI Middleware Snippet (15 Lines)

Add this middleware to any FastAPI application to automatically forward HTTP 5xx responses and unhandled exceptions to FlagAtlas:

```python
import os, httpx
from starlette.middleware.base import BaseHTTPMiddleware

class FlagAtlasIncidentMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_url=None, token=None, service="my-service"):
        super().__init__(app)
        self.url = (api_url or os.getenv("FLAGATLAS_API_URL", "http://127.0.0.1:8100")).rstrip("/") + "/api/incidents/ingest"
        self.headers = {"Authorization": f"Bearer {token or os.getenv('FLAGATLAS_TOKEN', '')}"}
        self.service = service

    async def dispatch(self, request, call_next):
        try:
            resp = await call_next(request)
            if resp.status_code >= 500:
                httpx.post(self.url, json={"service": self.service, "endpoint": request.url.path, "status_code": resp.status_code, "message": f"HTTP {resp.status_code} on {request.url.path}"}, headers=self.headers, timeout=0.5)
            return resp
        except Exception as exc:
            httpx.post(self.url, json={"service": self.service, "endpoint": request.url.path, "status_code": 500, "message": f"{type(exc).__name__}: {exc}"}, headers=self.headers, timeout=0.5)
            raise exc
```

### Usage in FastAPI

```python
from fastapi import FastAPI

app = FastAPI()
app.add_middleware(FlagAtlasIncidentMiddleware, service="order-service")
```

---

## 4. Node.js / Express Middleware Snippet

```javascript
const axios = require('axios')

function flagAtlasErrorHandler({ service = 'node-service', apiUrl = process.env.FLAGATLAS_API_URL || 'http://127.0.0.1:8100', token = process.env.FLAGATLAS_TOKEN } = {}) {
  return (err, req, res, next) => {
    const payload = {
      service,
      endpoint: req.path,
      status_code: res.statusCode >= 400 ? res.statusCode : 500,
      message: `${err.name || 'Error'}: ${err.message || 'Unhandled server error'}`,
    }
    axios.post(`${apiUrl.replace(/\/$/, '')}/api/incidents/ingest`, payload, {
      headers: { Authorization: `Bearer ${token}` },
      timeout: 500,
    }).catch(() => {})
    next(err)
  }
}

module.exports = { flagAtlasErrorHandler }
```

---

## 5. How FlagAtlas Correlates Incidents

1. **AST Code Match**: FlagAtlas queries its static AST code scan to identify which Flagsmith feature flags are evaluated or guard the failing `endpoint` path. Matching references yield genuine `file:line` locations.
2. **Temporal Proximity**: FlagAtlas inspects the cryptographic ledger for flag modifications occurring in a `[-5m, +60m]` window relative to the incident timestamp.
3. **Suspect Confidence Scoring**: Flags matching both the AST route callgraph and recent temporal ledger events receive elevated confidence scores (up to 98%).
4. **Action Service Rollback**: The top correlated suspect flag generates an actionable rollback proposal executable via preview, approve, apply.
