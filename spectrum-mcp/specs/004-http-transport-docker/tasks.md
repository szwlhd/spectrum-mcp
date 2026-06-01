# Tasks: HTTP Transport Mode & Docker Packaging

**Input**: Design documents from `specs/004-http-transport-docker/`
**Prerequisites**: plan.md ✅ | spec.md ✅ | research.md ✅ | data-model.md ✅ | contracts/http-api.md ✅ | quickstart.md ✅

> **Constitution Note**: Principle III (Stdio Transport) and Principle V (POC Simplicity) are
> intentionally violated by this feature. Justification documented in `plan.md` Complexity
> Tracking. All other principles (I, II, IV) remain fully enforced.

---

## Phase 1: Setup

**Purpose**: Add the `[http]` dependency extra so uvicorn is available for HTTP mode and in tests.
No user story work can begin until this is installed.

- [X] T001 Update `pyproject.toml` to add `uvicorn[standard]>=0.42.0` as a new `[http]` optional extra and extend the `dev` extra to pull in `http` deps (so `pip install -e ".[dev]"` includes uvicorn for tests) in `pyproject.toml`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Create the `http_server.py` module stub so all downstream test and implementation
tasks can import from it without `ModuleNotFoundError`. Required before any user story begins.

**⚠️ CRITICAL**: No user story work can begin until this phase is complete.

- [X] T002 Create `connector/http_server.py` with module docstring, public API stubs (`build_http_app`, `run_http`, `ApiKeyMiddleware`, `_health_endpoint`) each raising `NotImplementedError` — establishes import paths for TDD
- [X] T003 [P] Install updated dependencies with `pip install -e ".[dev]"` and verify `from starlette.testclient import TestClient` and `import uvicorn` succeed (smoke-check only, no new file)

**Checkpoint**: Foundation ready — all user story tests can now be imported without errors.

---

## Phase 3: User Story 1 — HTTP Transport Mode (Priority: P1) 🎯 MVP

**Goal**: `MCP_TRANSPORT=http` starts an SSE-capable HTTP server on a configurable host/port;
stdio mode is completely unchanged. Covers FR-001, FR-002, FR-003, FR-007, FR-008, FR-012, FR-013, FR-014.

**Independent Test**: Set `MCP_TRANSPORT=http MCP_HTTP_PORT=8765`, start the connector, verify
`GET /sse` responds with `Content-Type: text/event-stream` and `GET /sse` is reachable on port 8765.
No Docker or API key needed.

### Tests for User Story 1

> **Write these FIRST — verify they FAIL before implementing T006–T008**

- [X] T004 [P] [US1] Write failing unit tests `test_invalid_transport_exits` (MCP_TRANSPORT=banana → SystemExit(1)) and `test_invalid_port_exits` (MCP_HTTP_PORT=abc → SystemExit(1)) and `test_stdio_default_unchanged` (no MCP_TRANSPORT → run() calls stdio path) in `tests/unit/test_http_server.py`
- [X] T005 [P] [US1] Write failing integration test `test_sse_endpoint_accessible` — build app via `build_http_app()`, use Starlette `TestClient`, `GET /sse` returns 200 with `Content-Type: text/event-stream` in `tests/integration/test_http_transport.py`

### Implementation for User Story 1

- [X] T006 [US1] Implement `build_http_app(mcp_server, api_key, session_manager) -> Starlette` (baseline: wraps `mcp_server.sse_app()` with a Starlette outer app; no middleware or health route yet — those are US3/US4) in `connector/http_server.py`
- [X] T007 [US1] Implement `run_http(mcp_server, host, port, api_key, session_manager) -> None` using `uvicorn.run()` with a Starlette `lifespan` context manager that calls `session_manager.invalidate()` on shutdown in `connector/http_server.py`
- [X] T008 [US1] Update `connector/server.py` `run()` function: read `MCP_TRANSPORT` (default `stdio`), `MCP_HTTP_HOST` (default `0.0.0.0`), `MCP_HTTP_PORT` (default `8000`); exit(1) with named-value error on invalid transport; dispatch `http` → `run_http()`; dispatch `stdio` → existing `mcp_server.run()`; log transport mode at INFO on startup. Confirm: 3-tool surface unchanged.

**Checkpoint**: US1 fully functional. `MCP_TRANSPORT=http` starts SSE server; `stdio` (or absent) is identical to pre-feature behaviour.

---

## Phase 4: User Story 2 — Docker Container (Priority: P2)

**Goal**: A single `docker build .` produces a working container image; `docker run` with env vars
serves tool calls on port 8000; `docker stop` triggers graceful shutdown. Covers FR-009, FR-010, FR-011, SC-003, SC-004, SC-008.

**Independent Test**: Run `docker build -t spectrum-mcp:test .` from repo root (no host Python
needed), then `docker run --rm --network host -e MCP_TRANSPORT=http ... spectrum-mcp:test` and
verify `curl http://localhost:8000/sse` is reachable.

### Tests for User Story 2

> **Write these FIRST — verify they FAIL before implementing T010–T012**

- [X] T009 [P] [US2] Write failing unit tests `test_dockerfile_exists` (assert `Dockerfile` exists at repo root) and `test_dockerfile_has_no_secrets` (assert `Dockerfile` content contains none of: `PASSWORD`, `SECRET`, `TOKEN`, `KEY=` as hardcoded values) in `tests/unit/test_docker.py`

### Implementation for User Story 2

- [X] T010 [US2] Create `Dockerfile` at repo root: `FROM python:3.13-slim`, `WORKDIR /app`, copy `pyproject.toml` + `README.md` + `connector/`, `RUN pip install --no-cache-dir ".[http]"`, create non-root user `spectrum` with `useradd -m spectrum` and `chown -R spectrum /app`, `USER spectrum`, `EXPOSE 8000`, `ENV MCP_TRANSPORT=http MCP_HTTP_HOST=0.0.0.0 MCP_HTTP_PORT=8000`, `CMD ["python", "-m", "connector"]`
- [X] T011 [US2] Update `docker-compose.yml` to add `spectrum-mcp` service: `build: .`, `network_mode: host`, `environment:` block that reads `SPECTRUM_BASE_URL`, `SPECTRUM_USERNAME`, `SPECTRUM_PASSWORD`, `MCP_TRANSPORT`, `MCP_HTTP_PORT`, `MCP_API_KEY` from the environment (not hardcoded), optional `depends_on: [dcg-proxy]` in `docker-compose.yml`
- [X] T012 [US2] Create `.env.example` in repo root documenting all environment variables with placeholder values and descriptions — no real secrets; reference from `README.md` at `.env.example`

**Checkpoint**: US2 complete. Image builds cleanly; container runs HTTP mode; docker-compose starts both services. No host Python needed to run the connector.

---

## Phase 5: User Story 3 — API Key Access Control (Priority: P2)

**Goal**: When `MCP_API_KEY` is set, requests without `Authorization: Bearer <key>` are rejected
with 401 before any tool logic runs; `/health` always bypasses the key check. Covers FR-004, FR-005, SC-006.

**Independent Test**: Start connector in HTTP mode with `MCP_API_KEY=testkey`. `curl -H "Authorization: Bearer testkey" http://localhost:8000/sse` → accepted. `curl http://localhost:8000/sse` → 401 JSON. `curl http://localhost:8000/health` → 200 (no auth header needed).
No Docker needed.

### Tests for User Story 3

> **Write these FIRST — verify they FAIL before implementing T015–T016**

- [X] T013 [P] [US3] Write failing unit tests `test_api_key_valid_passes`, `test_api_key_invalid_returns_401`, `test_api_key_health_bypass` (health always 200), `test_no_api_key_no_auth` (all requests pass when no key configured) using Starlette `TestClient` against `build_http_app()` in `tests/unit/test_http_server.py`
- [X] T014 [P] [US3] Write failing integration tests `test_401_when_key_set_and_missing_header` and `test_accepts_valid_bearer_token` using Starlette `TestClient` in `tests/integration/test_http_transport.py`

### Implementation for User Story 3

- [X] T015 [US3] Implement `ApiKeyMiddleware(BaseHTTPMiddleware)` in `connector/http_server.py`: skip middleware if `request.url.path == "/health"`; if key configured and header absent or wrong → return `JSONResponse({"error": "Unauthorized"}, status_code=401)`; key value never logged
- [X] T016 [US3] Update `build_http_app()` in `connector/http_server.py` to wrap the outer Starlette app with `Middleware(ApiKeyMiddleware, api_key=api_key)` when `api_key` is set; update `connector/server.py` to read `MCP_API_KEY` env var and log `WARNING` when in HTTP mode with no key in `connector/server.py` and `connector/http_server.py`

**Checkpoint**: US3 complete. Unauthenticated requests rejected in under 100 ms; `/health` remains accessible without a key.

---

## Phase 6: User Story 4 — Health Check Endpoint (Priority: P3)

**Goal**: `GET /health` returns `{"status": "ok", "transport": "sse"}` in under 500 ms at all times;
liveness-only (does not probe Spectrum backend); bypasses API key. Covers FR-006, SC-005.

**Independent Test**: Start connector in HTTP mode (with or without `MCP_API_KEY`).
`curl http://localhost:8000/health` returns `{"status": "ok", "transport": "sse"}` with HTTP 200.
No Docker or live Spectrum needed.

### Tests for User Story 4

> **Write these FIRST — verify they FAIL before implementing T019–T020**

- [X] T017 [P] [US4] Write failing unit tests `test_health_returns_200`, `test_health_returns_correct_json` (status=ok, transport=sse), and `test_health_always_200_even_when_key_configured` using Starlette `TestClient` against `build_http_app()` in `tests/unit/test_http_server.py`
- [X] T018 [P] [US4] Write failing integration test `test_health_response_format` using Starlette `TestClient` in `tests/integration/test_http_transport.py`

### Implementation for User Story 4

- [X] T019 [US4] Implement `_health_endpoint(request) -> JSONResponse` async function returning `JSONResponse({"status": "ok", "transport": "sse"})` in `connector/http_server.py`
- [X] T020 [US4] Update `build_http_app()` in `connector/http_server.py` to compose final Starlette app: `Route("/health", _health_endpoint)` as top-level route + `Mount("/", mcp_server.sse_app())` — replaces the plain `mcp_server.sse_app()` from T006; `ApiKeyMiddleware` from T015 wraps this composed app (not the SSE inner app) in `connector/http_server.py`

**Checkpoint**: All 4 user stories independently functional. Full feature surface complete.

---

## Phase 7: Polish & Cross-Cutting Concerns

- [X] T021 [P] Update `README.md` with HTTP mode usage section (env vars table, quick-start commands), Docker section (build + run commands), and link to `specs/004-http-transport-docker/quickstart.md` in `README.md`
- [X] T022 [P] Run full existing test suite (`pytest tests/ -v`) and confirm zero regressions — all pre-feature tests pass in stdio mode unchanged (SC-007)
- [X] T023 Run `quickstart.md` end-to-end validation: local HTTP mode, Docker build, Docker Compose — confirm each step in `specs/004-http-transport-docker/quickstart.md` works as documented

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1 (needs updated deps installed) — BLOCKS all user stories
- **US1 (Phase 3)**: Depends on Phase 2 — core transport; US2/US3/US4 cannot be completed without it
- **US2 (Phase 4)**: Depends on US1 — container packages and runs the HTTP server
- **US3 (Phase 5)**: Depends on US1 — middleware wraps the HTTP server built in US1
- **US4 (Phase 6)**: Depends on US1 — health route is composed into the app built in US1
- **Polish (Phase 7)**: Depends on all desired stories being complete

### User Story Dependencies

```
Phase 1 (T001)
    └── Phase 2 (T002, T003)
            └── US1 (T004–T008)  ← P1 MVP
                    ├── US2 (T009–T012)  ← P2, independently testable via Docker
                    ├── US3 (T013–T016)  ← P2, independently testable via HTTP
                    └── US4 (T017–T020)  ← P3, independently testable via HTTP
                            └── Polish (T021–T023)
```

> US2, US3, and US4 all depend on US1 but are **independent of each other** and can be
> worked on in parallel once US1 is complete.

---

## Parallel Execution Examples

### Phase 3 — US1 (after T002 complete)

```
# Write tests in parallel (different files, no dependencies):
T004: tests/unit/test_http_server.py  (unit tests for transport dispatch)
T005: tests/integration/test_http_transport.py  (SSE endpoint accessible)

# Then implement in order (T005 imports build_http_app, which depends on T006):
T006 → T007 → T008
```

### Phase 4+5+6 — US2, US3, US4 in parallel (after T008 complete)

```
# All three stories can run in parallel:
Developer A → US2: T009, T010, T011, T012  (Dockerfile, docker-compose)
Developer B → US3: T013, T014, T015, T016  (ApiKeyMiddleware)
Developer C → US4: T017, T018, T019, T020  (health endpoint)
```

### Polish Phase

```
# T021 and T022 can run in parallel:
T021: README.md update  (no test runner dependency)
T022: pytest regression run  (no file editing)
# T023: must run after T021 and T022 are verified
```

---

## Implementation Strategy

### MVP (User Story 1 Only)

1. Complete **Phase 1** (T001) — install deps
2. Complete **Phase 2** (T002–T003) — module stubs
3. Complete **Phase 3** (T004–T008) — HTTP transport core
4. **STOP and VALIDATE**: `MCP_TRANSPORT=http python -m connector` works; SSE endpoint reachable; stdio unchanged
5. Ship MVP — platform engineers can host the connector via HTTP

### Incremental Delivery

1. Foundation + US1 → HTTP transport works (MVP)
2. Add US2 → Container image available; `docker build && docker run`
3. Add US3 → Endpoint secured with API key
4. Add US4 → Health check for orchestration probes
5. Polish → Docs, regression confirmation

---

## Task Summary

| Phase | Story | Tasks | Count |
|-------|-------|-------|-------|
| 1 Setup | — | T001 | 1 |
| 2 Foundational | — | T002–T003 | 2 |
| 3 Implementation | US1 (P1) | T004–T008 | 5 |
| 4 Implementation | US2 (P2) | T009–T012 | 4 |
| 5 Implementation | US3 (P2) | T013–T016 | 4 |
| 6 Implementation | US4 (P3) | T017–T020 | 4 |
| 7 Polish | — | T021–T023 | 3 |
| **Total** | | **T001–T023** | **23** |

**Parallel opportunities**: 8 tasks marked `[P]` across all phases
**MVP scope**: Phases 1–3 only (T001–T008) — 8 tasks to deliver core HTTP transport

