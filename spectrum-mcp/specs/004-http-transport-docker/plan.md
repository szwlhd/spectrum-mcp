# Implementation Plan: HTTP Transport Mode & Docker Packaging

**Branch**: `004-http-transport-docker` | **Date**: 2026-03-24 | **Spec**: `specs/004-http-transport-docker/spec.md`
**Input**: Feature specification from `specs/004-http-transport-docker/spec.md`

---

## Summary

Add an HTTP (SSE) transport mode to the Spectrum MCP Connector alongside the existing stdio mode,
controlled by a single `MCP_TRANSPORT` environment variable. When `http` is selected, the server
builds a Starlette app using FastMCP's built-in `sse_app()`, wraps it with optional API key
middleware and a `/health` liveness endpoint, and serves it with uvicorn on a configurable
host/port. Provide a `Dockerfile` so the connector can be packaged as a container and deployed
anywhere without a host Python environment. All three MCP tools (`search`, `describe`, `execute`)
and the stdio transport are unaffected.

**Transport mechanism**: `mcp 1.26.0` FastMCP `sse_app()` returns a plain Starlette app. We
compose middleware and routes onto it, then hand it to `uvicorn.run()`. No third-party HTTP
framework is introduced beyond `uvicorn` (already a transitive dependency).

---

## Technical Context

**Language/Version**: Python 3.13 (`requires-python = ">=3.11"` in pyproject.toml)
**Primary Dependencies**: `mcp 1.26.0` (FastMCP + Starlette 0.52 + uvicorn 0.42 as transitives)
**Storage**: None — catalog is read-only file; no new persistence introduced
**Testing**: `pytest` + `pytest-asyncio`; Starlette `TestClient` for HTTP unit tests
**Target Platform**: Linux container (Docker) + macOS developer workstation
**Project Type**: Network service (HTTP) + CLI tool (stdio) — dual-mode
**Performance Goals**: ≥ 5 concurrent clients; health endpoint < 500 ms; 401 rejection < 100 ms
**Constraints**: No new MCP tool registrations; no secrets baked into Docker image
**Scale/Scope**: Single-instance; one Spectrum server per container

---

## Constitution Check

*Re-evaluated post-design (Phase 1 complete).*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Gateway-First | Does this feature register any MCP tool beyond `spectrum_actions_search`, `.describe`, `.execute`? | ✅ No new tools registered |
| II | Catalog-as-Source-of-Truth | Is every new action/capability declared in `actions.seed.json` before implementation? | ✅ No new catalog actions — transport is orthogonal |
| III | Stdio Transport | Does any new code open an HTTP server or socket? | ⚠️ YES — intentional violation (see Complexity Tracking) |
| IV | Test-First | Will failing tests be written before implementation begins? | ✅ Test files scaffolded as first task |
| V | POC Simplicity | Does this introduce HTTP transport? | ⚠️ YES — intentional violation (see Complexity Tracking) |

> **Legend**: ✅ Pass · ❌ Violation (blocker) · ⚠️ Needs justification in Complexity Tracking

---

## Project Structure

### Documentation (this feature)

```text
specs/004-http-transport-docker/
├── plan.md              ← this file
├── research.md          ← Phase 0 complete
├── data-model.md        ← Phase 1 complete
├── quickstart.md        ← Phase 1 complete
├── contracts/
│   └── http-api.md      ← Phase 1 complete
└── tasks.md             ← Phase 2 (created by /speckit.tasks)
```

### Source Code Changes

```text
connector/
├── server.py            MODIFY  — transport dispatch in run(); HTTP runner
├── http_server.py       NEW     — Starlette app builder, ApiKeyMiddleware, health route
└── (all other files)    UNCHANGED

tests/
├── unit/
│   └── test_http_server.py     NEW  — middleware, health, transport config unit tests
└── integration/
    └── test_http_transport.py  NEW  — health + 401 via TestClient; tool calls (live)

Dockerfile               NEW     — python:3.13-slim, non-root, EXPOSE 8000
docker-compose.yml       MODIFY  — add spectrum-mcp service
pyproject.toml           MODIFY  — add uvicorn to [http] optional extra
```

---

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|--------------------------------------|
| Principle III — HTTP server | Feature goal is hosting the connector as a shared network service; stdio cannot serve multiple simultaneous clients | stdio is inherently 1-process-1-client; no topology change possible without HTTP |
| Principle V — HTTP transport | POC gateway model has been validated (60+ catalog actions, all 3 tools working); graduating to hosted deployment is the explicit next step requested by the user | Remaining stdio-only prevents containerised deployment and multi-client usage which are the stated goals of this feature |

---

## Implementation Phases

---

### Phase 0: Research ✅ COMPLETE

All NEEDS CLARIFICATION items resolved. See `research.md` for full findings.

**Key decisions locked:**
- Transport: FastMCP `sse_app()` (SSE) + uvicorn
- API key: Starlette `BaseHTTPMiddleware`
- Health: wrapping Starlette app with top-level `/health` route
- Graceful shutdown: Starlette `lifespan` async context manager
- Dockerfile base: `python:3.13-slim`, non-root user `spectrum`

---

### Phase 1: Design & Contracts ✅ COMPLETE

| Artifact | Status | Path |
|----------|--------|------|
| `research.md` | ✅ | `specs/004-http-transport-docker/research.md` |
| `data-model.md` | ✅ | `specs/004-http-transport-docker/data-model.md` |
| `contracts/http-api.md` | ✅ | `specs/004-http-transport-docker/contracts/http-api.md` |
| `quickstart.md` | ✅ | `specs/004-http-transport-docker/quickstart.md` |

---

### Phase 2: Implementation Tasks

> **Tasks file** will be generated by `/speckit.tasks`. Summary of task groups below.

#### Task Group A — Package & Dependencies
- `pyproject.toml`: add `uvicorn[standard]>=0.42.0` to new `[project.optional-dependencies]` `http` section; update `dev` extra to include `http` deps for test runs.

#### Task Group B — Tests First (TDD — RED phase)
- `tests/unit/test_http_server.py`:
  - `test_health_returns_200` — GET /health → 200, body `{"status":"ok","transport":"sse"}`
  - `test_api_key_valid_passes` — valid Bearer key → call_next invoked
  - `test_api_key_invalid_returns_401` — wrong key → 401 `{"error":"Unauthorized"}`
  - `test_api_key_health_bypass` — /health bypasses key check
  - `test_no_api_key_no_auth` — key not configured → no 401
  - `test_invalid_transport_exits` — `MCP_TRANSPORT=banana` → `SystemExit(1)`
  - `test_invalid_port_exits` — `MCP_HTTP_PORT=abc` → `SystemExit(1)`
- `tests/integration/test_http_transport.py`:
  - `test_health_via_test_client` — Starlette TestClient GET /health
  - `test_401_when_key_set_and_missing` — TestClient without auth header
  - `test_mcp_sse_endpoint_accessible` — GET /sse responds with SSE content-type

#### Task Group C — `connector/http_server.py` (new module)
```python
# Public API:
def build_http_app(mcp_server, api_key, session_manager) -> Starlette
def run_http(mcp_server, host, port, api_key, session_manager) -> None
class ApiKeyMiddleware(BaseHTTPMiddleware)  # skip /health; check Authorization header
async def _health_endpoint(request) -> JSONResponse  # {"status":"ok","transport":"sse"}
```

#### Task Group D — `connector/server.py` update
- Read `MCP_TRANSPORT`, `MCP_HTTP_HOST`, `MCP_HTTP_PORT`, `MCP_API_KEY`.
- Validate `MCP_TRANSPORT` on startup → exit 1 if invalid value.
- Update `run()` to dispatch:
  - `"stdio"` → `mcp_server.run()` (existing path, unchanged)
  - `"http"` → `run_http(mcp_server, host, port, api_key, _session_manager)`
- Log transport mode at INFO on startup.
- Log WARNING if HTTP mode + no API key.

#### Task Group E — `Dockerfile`
```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY connector/ ./connector/
RUN pip install --no-cache-dir ".[http]"
RUN useradd -m spectrum && chown -R spectrum /app
USER spectrum
EXPOSE 8000
ENV MCP_TRANSPORT=http MCP_HTTP_HOST=0.0.0.0 MCP_HTTP_PORT=8000
CMD ["python", "-m", "connector"]
```

#### Task Group F — `docker-compose.yml` update
- Add `spectrum-mcp` service using built image or `build: .`
- `network_mode: host` (matches existing nginx service; allows reaching Spectrum at 127.0.0.1)
- `environment:` referencing `.env` file (not hardcoded values)
- `depends_on: dcg-proxy` (optional, ensures proxy is up first)

#### Task Group G — README / Quickstart
- Update project `README.md` to document `MCP_TRANSPORT=http` usage.
- `quickstart.md` already written in Phase 1.

---

## Risk Register

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| SSE client compatibility gaps | Low | Medium | Test with JetBrains Copilot + curl; document SSE endpoint paths |
| Starlette lifespan not triggered on `docker stop` | Low | Low | uvicorn handles SIGTERM → lifespan shutdown; verified in research |
| Port conflict in compose environment | Medium | Low | Error message names port; `MCP_HTTP_PORT` override documented |
| API key visible in `docker inspect` env | Medium | Medium | Document to use Docker secrets or env file; warn in quickstart |
| `uvicorn` not found in container (missing extra) | Low | High | `.[http]` extra declared in Dockerfile RUN; CI test validates |

---

## Post-Design Constitution Re-check

After Phase 1 design:
- **Principle I**: ✅ Confirmed — `connector/http_server.py` and `server.py` changes do not register any new MCP tools.
- **Principle II**: ✅ Confirmed — no new catalog entries; transport layer is transparent.
- **Principle III**: ⚠️ Justified violation — see Complexity Tracking above.
- **Principle IV**: ✅ Tests are scaffolded as the first task (Task Group B before C/D).
- **Principle V**: ⚠️ Justified violation — see Complexity Tracking above.

