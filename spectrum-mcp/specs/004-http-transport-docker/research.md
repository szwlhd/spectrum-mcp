# Research: HTTP Transport Mode & Docker Packaging

**Feature**: `004-http-transport-docker`
**Date**: 2026-03-24
**Status**: Complete — all NEEDS CLARIFICATION resolved

---

## 1. FastMCP HTTP Transport Support

**Question**: Does the installed `mcp` SDK expose an HTTP transport, and how is it activated?

**Finding**: `mcp 1.26.0` (FastMCP) supports three transports via the `run()` entry point:

```python
mcp_server.run(transport: Literal['stdio', 'sse', 'streamable-http'] = 'stdio')
```

Two HTTP-capable transports exist:

| Transport | ASGI method | Routes exposed |
|-----------|-------------|----------------|
| `sse` | `mcp_server.sse_app()` | `GET /sse`, `POST /messages` |
| `streamable-http` | `mcp_server.streamable_http_app()` | `POST /mcp` |

Both return a plain **Starlette** app, allowing arbitrary routes and middleware to be composed before serving.

**Decision**: Use `sse` transport.

**Rationale**: SSE (`GET /sse` + `POST /messages`) is the established MCP-over-HTTP pattern and is supported by the widest range of MCP clients including JetBrains Copilot. `streamable-http` is newer and client support is narrower.

**Alternatives considered**: `streamable-http` — rejected for V1 due to narrower client support.

---

## 2. Running the Starlette App with Host/Port Control

**Question**: `FastMCP.run(transport='sse')` does not accept `host`/`port` parameters. How do we bind to a configurable address?

**Finding**: `mcp_server.sse_app()` returns a `starlette.applications.Starlette` object. We can pass this directly to `uvicorn.run()` which accepts `host`, `port`, and all other bind parameters.

```python
import uvicorn
app = mcp_server.sse_app()          # Starlette app
uvicorn.run(app, host="0.0.0.0", port=8000)
```

**uvicorn 0.42.0** is already present in the venv as a transitive dependency of `mcp`. It needs to be declared explicitly in `pyproject.toml` so it is available in the container image.

**Decision**: Use `uvicorn.run()` directly with the Starlette app.

**Rationale**: Direct uvicorn gives full control over host/port without patching FastMCP internals.

---

## 3. API Key Middleware

**Question**: How to enforce `Authorization: Bearer <key>` on every inbound MCP request without intercepting the `/health` probe?

**Finding**: Starlette's `BaseHTTPMiddleware` runs before routes are dispatched, making it the correct intercept layer. The `/health` route can be excluded by path check. Since we compose the Starlette app before serving, we wrap it with `Middleware(ApiKeyMiddleware)`.

```python
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware

class ApiKeyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        if request.url.path == "/health":
            return await call_next(request)   # bypass
        if api_key and not _valid(request, api_key):
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        return await call_next(request)
```

**Decision**: Starlette `BaseHTTPMiddleware` with path-based bypass for `/health`.

**Rationale**: Zero new dependencies; fully testable by sending raw HTTP requests.

**Alternatives considered**: FastAPI dependency injection — rejected (adds FastAPI as a dependency with no other benefit).

---

## 4. Health Check Endpoint

**Question**: How to add a `/health` route to the Starlette app returned by `sse_app()`?

**Finding**: Starlette apps expose `.routes` as a mutable list, but the idiomatic pattern is to create a new `Starlette` (or `Router`) that mounts the original app alongside the health route. The simplest approach: create a new Starlette app that has both routes.

```python
from starlette.routing import Route, Mount
from starlette.responses import JSONResponse

async def health(request):
    return JSONResponse({"status": "ok", "transport": "sse"})

# Compose
app = Starlette(routes=[
    Route("/health", health, methods=["GET"]),
    Mount("/", mcp_server.sse_app()),
])
```

**Decision**: Compose a wrapping Starlette app with `/health` as a top-level route.

**Rationale**: Clean composition, no monkey-patching, middleware still applies.

---

## 5. Graceful Shutdown & Session Invalidation

**Question**: How do we ensure the Spectrum session token is invalidated when the container receives SIGTERM?

**Finding**: Uvicorn supports ASGI lifespan events. Starlette accepts a `lifespan` async context manager. When uvicorn receives SIGTERM, it triggers the lifespan shutdown phase, which runs our cleanup code before the process exits.

```python
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    yield                              # startup complete
    if _session_manager:
        await _session_manager.invalidate()

app = Starlette(lifespan=lifespan, routes=[...])
```

**Decision**: Starlette lifespan context manager for async session cleanup.

**Rationale**: Platform-native shutdown hook — works with uvicorn, Docker, Kubernetes SIGTERM.

---

## 6. Dockerfile

**Question**: What base image, user, and structure is appropriate for the connector?

**Finding**:
- Python version in use: **3.13.7**. Base image: `python:3.13-slim` (minimal, widely used).
- Package install: `COPY pyproject.toml` + `pip install -e .` or `pip install .` (non-editable for containers).
- No system dependencies beyond what `pip` provides; `slim` image is sufficient.
- Non-root user best practice: create a `spectrum` user with `useradd -m spectrum`.
- Port: `EXPOSE 8000` (default `MCP_HTTP_PORT`).
- Entrypoint: `python -m connector` (existing `__main__.py` entry point).
- Single-stage build for V1 (multi-stage optimisation deferred per spec non-goals).
- Secrets: never in `ENV`/`ARG` at build time — all via runtime `--env` or compose `environment:`.

**Decision**: `python:3.13-slim`, single-stage, non-root user `spectrum`, `EXPOSE 8000`.

**Alternatives considered**: `python:3.13-alpine` — rejected (musl libc can cause issues with some Python C extensions; slim is safer and only slightly larger).

---

## 7. docker-compose.yml Update

**Question**: Should the `spectrum-mcp` container be added to the existing `docker-compose.yml`?

**Finding**: The existing `docker-compose.yml` runs an nginx proxy for Spectrum-side routing with `network_mode: host`. Adding the MCP connector service alongside it is straightforward. `network_mode: host` on the MCP service allows it to reach Spectrum at `127.0.0.1:18080` without port forwarding.

**Decision**: Add `spectrum-mcp` service to `docker-compose.yml` with `network_mode: host`.

---

## 8. Environment Variables Summary

| Variable | Default | Purpose |
|----------|---------|---------|
| `MCP_TRANSPORT` | `stdio` | `stdio` or `http`; invalid value → exit 1 |
| `MCP_HTTP_HOST` | `0.0.0.0` | Bind address for HTTP mode |
| `MCP_HTTP_PORT` | `8000` | Bind port for HTTP mode |
| `MCP_API_KEY` | _(none)_ | Bearer token for HTTP auth; if absent, warning logged, all requests accepted |
| `SPECTRUM_BASE_URL` | `http://localhost:18080` | Existing — unchanged |
| `SPECTRUM_USERNAME` | _(none)_ | Existing — unchanged |
| `SPECTRUM_PASSWORD` | _(none)_ | Existing — unchanged |
| `SPECTRUM_TOKEN_TTL` | `60` | Existing — unchanged |

---

## 9. Tests Strategy

**Unit tests** (`tests/unit/test_http_server.py`):
- `ApiKeyMiddleware`: valid key → pass-through; invalid key → 401; no key configured → pass-through.
- `/health`: returns 200 + correct JSON.
- Transport dispatch: `MCP_TRANSPORT=http` → calls `run_http()`; `stdio` → calls `run_stdio()`; invalid → `SystemExit(1)`.

**Integration tests** (`tests/integration/test_http_transport.py`):
- Start the Starlette app in an ASGI test client (Starlette `TestClient` or `httpx.AsyncClient`).
- Verify `/health` returns 200.
- Verify 401 when API key enforced and missing.
- Tool call flow: `search → describe → execute` via HTTP (requires live Spectrum; marked with `@pytest.mark.integration`).

---

## Resolution Summary

| # | NEEDS CLARIFICATION | Resolution |
|---|---------------------|-----------|
| 1 | FastMCP HTTP transport API | `mcp_server.sse_app()` → Starlette app |
| 2 | Host/port control | `uvicorn.run(app, host=..., port=...)` |
| 3 | API key enforcement | `BaseHTTPMiddleware` with path bypass |
| 4 | Health endpoint composition | Wrapping Starlette app with top-level Route |
| 5 | Graceful shutdown | Starlette `lifespan` async context manager |
| 6 | Dockerfile base image | `python:3.13-slim` single-stage |
| 7 | Docker Compose integration | `network_mode: host` alongside nginx service |

