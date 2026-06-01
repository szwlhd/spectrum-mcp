# Data Model: HTTP Transport Mode & Docker Packaging

**Feature**: `004-http-transport-docker`
**Date**: 2026-03-24

This feature introduces no persistent storage and no changes to the Action Catalog data model.
The entities below are runtime configuration and response value objects only.

---

## Entities

### TransportConfig

Resolved once at process startup from environment variables. Immutable after startup.

| Field | Type | Source | Default | Notes |
|-------|------|--------|---------|-------|
| `mode` | `Literal['stdio', 'http']` | `MCP_TRANSPORT` env | `stdio` | Invalid value → `SystemExit(1)` |
| `http_host` | `str` | `MCP_HTTP_HOST` env | `0.0.0.0` | Only read when `mode == 'http'` |
| `http_port` | `int` | `MCP_HTTP_PORT` env | `8000` | Only read when `mode == 'http'`; port conflict → `SystemExit(1)` |

**Validation rules**:
- `mode` must be exactly `stdio` or `http` (case-sensitive). Any other value → exit 1 with message:
  `"Invalid MCP_TRANSPORT value '<value>'. Accepted: stdio, http"`.
- `http_port` must be parseable as `int`. Non-integer value → `SystemExit(1)`.
- `http_port` must be ≥ 1 and ≤ 65535.

---

### ApiKeyConfig

Controls request-level authentication when running in HTTP mode.

| Field | Type | Source | Default | Notes |
|-------|------|--------|---------|-------|
| `key` | `str \| None` | `MCP_API_KEY` env | `None` | `None` → unauthenticated (warning logged) |
| `enabled` | `bool` | derived | `False` | `True` iff `key is not None and key != ""` |

**Behaviour rules**:
- `enabled=True`: every request must carry `Authorization: Bearer <key>`. Mismatch → 401.
- `enabled=False` + HTTP mode: log at `WARNING` level that the endpoint is unauthenticated.
- `enabled=False` + stdio mode: no authentication logic runs.
- The `key` value is **never** logged at any level.

---

### HealthResponse

JSON payload returned by `GET /health`.

| Field | Type | Value |
|-------|------|-------|
| `status` | `str` | Always `"ok"` |
| `transport` | `str` | `"sse"` (fixed for this implementation) |

Example:
```json
{
  "status": "ok",
  "transport": "sse"
}
```

**Behaviour rules**:
- Response is returned within 500 ms under normal (non-overloaded) conditions.
- Response is always 200 regardless of Spectrum backend availability (liveness probe only).
- The `/health` route bypasses API key middleware even when `ApiKeyConfig.enabled=True`.

---

### HttpServerConfig

Aggregates all HTTP-mode runtime settings.

| Field | Type | Derived from |
|-------|------|--------------|
| `transport` | `TransportConfig` | env vars |
| `api_key` | `ApiKeyConfig` | env vars |
| `log_access` | `bool` | always `False` (access logs go to stderr via uvicorn) |

---

## State Transitions

```
Process starts
     │
     ▼
Read MCP_TRANSPORT
     │
     ├─── "stdio" ──────────────────► Run FastMCP stdio loop (no HTTP state)
     │
     ├─── "http" ───┬───────────────► Build Starlette app
     │              │                   ├── Mount /health route
     │              │                   ├── Apply ApiKeyMiddleware (if key set)
     │              │                   └── Mount FastMCP SSE app at /
     │              └───────────────► uvicorn.run(app, host, port)
     │                                   │
     │                                   ▼
     │                               Serving requests
     │                                   │
     │                               SIGTERM received
     │                                   │
     │                               Starlette lifespan shutdown
     │                                   ├── _session_manager.invalidate()
     │                                   └── exit(0)
     │
     └─── other ──────────────────── exit(1) + clear error message
```

---

## No Catalog Changes

This feature does not add, modify, or remove any entries from
`connector/catalog/actions.seed.json`. The three MCP tools (`search`, `describe`, `execute`)
are unchanged. Their input/output contracts are transport-agnostic.

