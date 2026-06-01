# Feature Specification: Spectrum Session-Based Authentication

**Feature Branch**: `002-spectrum-session-auth`
**Created**: 2026-03-10
**Status**: Draft

## Objective

Replace the current Basic Auth mechanism in the Spectrum MCP Connector with a session token-based
authentication model. The connector will fetch a short-lived Bearer token from Spectrum's security
endpoint using existing `SPECTRUM_USERNAME` / `SPECTRUM_PASSWORD` credentials, cache and reuse the
token for all subsequent API calls, automatically refresh it on 401 responses, and invalidate it on
clean shutdown.

This is fully internal to the connector — callers (MCP tools, agents) are unaware of any auth change.

## Target Users

- **Precisely engineers** running the connector locally during development
- **Customer deployments** running the connector in their environment against their Spectrum instance
- **The connector itself** — session management is transparent to all three MCP tools

## Non-Goals

- OAuth2 / OIDC flows
- Multi-tenant token isolation (each connector process uses one set of credentials)
- Token storage across process restarts (in-memory only for POC)
- UI or portal for credential management

## Assumptions

1. Spectrum's token endpoint is `GET /security/rest/token/access/{ttl}?noCache={timestamp}` where `ttl`
   is the token lifetime in minutes (default 60).
2. The token endpoint accepts Basic Auth (`Authorization: Basic base64(user:pass)`) and returns JSON
   with an `access_token` field.
3. All Spectrum REST endpoints accept `Authorization: Bearer {token}` in place of Basic Auth.
4. A 401 response from any Spectrum endpoint means the token has expired or been invalidated and a
   single retry with a fresh token is sufficient.
5. Token invalidation endpoint is `POST /security/rest/token/logout` with `Authorization: Bearer {token}`.
6. Existing `.env` / `mcp.json` env vars `SPECTRUM_USERNAME` and `SPECTRUM_PASSWORD` are reused — no
   new configuration keys are required beyond an optional `SPECTRUM_TOKEN_TTL` (default 60 minutes).
7. The connector is single-process; no cross-process token sharing is needed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Transparent Token Acquisition (Priority: P1)

The connector starts and a tool call is made. The session manager fetches a token on first use,
attaches it as a Bearer header, and the Spectrum API call succeeds — all without any change to
tool input/output contracts.

**Acceptance Scenarios**:

1. **Given** valid credentials in `.env`, **When** any action is executed for the first time,
   **Then** the connector calls `GET /security/rest/token/access/60` once, caches the token,
   and the Spectrum API call succeeds with `Authorization: Bearer {token}`.
2. **Given** the token is already cached, **When** a second action is executed,
   **Then** no new token request is made — the cached token is reused.
3. **Given** credentials are missing, **When** a token fetch is attempted,
   **Then** the connector raises a structured `UPSTREAM_ERROR` with a clear message and does
   not attempt the Spectrum API call.

---

### User Story 2 — Automatic Token Refresh on 401 (Priority: P1)

The Spectrum server returns 401 (token expired mid-session). The session manager transparently
fetches a new token and retries the original request exactly once — the tool caller receives the
correct result, not an error.

**Acceptance Scenarios**:

1. **Given** a cached token that has expired, **When** Spectrum returns 401,
   **Then** the session manager fetches a new token and retries the request once.
2. **Given** the retry also returns 401 (bad credentials), **Then** the connector returns a
   structured `UPSTREAM_ERROR` with code `AUTH_ERROR` and does not retry again.
3. **Given** Spectrum returns a non-401 error (e.g. 500), **Then** no token refresh is attempted.

---

### User Story 3 — Clean Token Invalidation on Shutdown (Priority: P2)

When the connector process exits cleanly, the current token is invalidated on the Spectrum server
to avoid orphaned sessions.

**Acceptance Scenarios**:

1. **Given** a cached token, **When** the process receives SIGTERM or exits normally,
   **Then** `POST /security/rest/token/logout` is called with `Authorization: Bearer {token}`.
2. **Given** the logout call fails (network error), **Then** the failure is logged at WARN level
   and the process exits normally — logout failure must not block shutdown.
3. **Given** no token has been acquired (e.g. first call never made), **Then** no logout is attempted.

---

### User Story 4 — Session Manager is Fully Internal (Priority: P1)

The three MCP tools (`search`, `describe`, `execute`) and the `ExecuteService` / `SpectrumHttpClient`
chain have no knowledge of tokens. Auth is injected at the HTTP transport layer only.

**Acceptance Scenarios**:

1. **Given** the session manager is introduced, **When** existing unit tests for `ExecuteService`,
   `SearchService`, and `DescribeService` are run, **Then** all tests pass without modification.
2. **Given** a mock session manager that always returns `"test-token"`, **When** `SpectrumHttpClient`
   makes a REST call, **Then** the outgoing request has `Authorization: Bearer test-token`.

## Functional Requirements

### FR-001 — `SpectrumSessionManager` service
- A new class `SpectrumSessionManager` in `connector/services/session_manager.py`
- Constructor accepts: `base_url`, `username`, `password`, `token_ttl_minutes` (default 60)
- Exposes: `async get_token() -> str`, `async invalidate() -> None`
- `get_token()` returns the cached token if available, otherwise fetches a new one
- Thread/task-safe: concurrent calls must not trigger multiple simultaneous token fetches
  (use `asyncio.Lock`)

### FR-002 — Token fetch
- `GET {base_url}/security/rest/token/access/{ttl}?noCache={timestamp_ms}`
- Request header: `Authorization: Basic base64(username:password)`, `Accept: application/json`
- Response: parse `access_token` field from JSON body
- On HTTP error or missing field: raise `UpstreamError` with `AUTH_ERROR` code

### FR-003 — Bearer token injection in `SpectrumHttpClient`
- `SpectrumHttpClient.__init__` accepts an optional `session_manager: SpectrumSessionManager | None`
- When `session_manager` is set, all outgoing REST/GraphQL requests use `Authorization: Bearer {token}`
  instead of Basic Auth
- Basic Auth (`self._auth`) is used as fallback when no session manager is set (backwards compatible)

### FR-004 — Automatic retry on 401
- In `_call_rest` and `_call_graphql`, on `HTTPStatusError` with status 401:
  1. Call `session_manager.clear_token()` to discard the cached token
  2. Fetch a fresh token via `session_manager.get_token()`
  3. Retry the request once with the new token
  4. If retry also returns 401: raise `UpstreamError` with `AUTH_ERROR` (do not retry again)

### FR-005 — Token invalidation on shutdown
- `connector/server.py` registers an `atexit` handler and SIGTERM handler
- On exit: calls `await session_manager.invalidate()` (best-effort, swallow exceptions)
- Logs `INFO` on successful invalidation, `WARNING` on failure

### FR-006 — New error code `AUTH_ERROR`
- Add `AUTH_ERROR = "AUTH_ERROR"` to `ErrorCode` enum in `connector/models/errors.py`
- Used when token fetch fails or both original + retry return 401

### FR-007 — Configuration
- `SPECTRUM_TOKEN_TTL` env var (integer, minutes) — optional, default 60
- All existing env vars (`SPECTRUM_BASE_URL`, `SPECTRUM_USERNAME`, `SPECTRUM_PASSWORD`) unchanged
- Session manager is only instantiated when `SPECTRUM_USERNAME` is set

## Success Criteria

1. All three MCP tools continue to work end-to-end with zero changes to their input/output contracts
2. Token is fetched exactly once per session and reused across multiple tool calls
3. A simulated 401 triggers exactly one token refresh and one retry — no more
4. Process exit triggers a best-effort logout call to Spectrum
5. All existing unit tests pass without modification
6. New unit tests cover: token fetch, cache hit, 401 retry, double-401 failure, invalidation

## Key Entities

| Entity | Description |
|--------|-------------|
| `SpectrumSessionManager` | Owns token lifecycle: fetch, cache, refresh, invalidate |
| `SpectrumHttpClient` | HTTP transport — consumes token from session manager |
| `ErrorCode.AUTH_ERROR` | New structured error code for auth failures |
| `SPECTRUM_TOKEN_TTL` | Optional env var controlling token lifetime (minutes) |

## Dependencies

- Feature 001 (Spectrum MCP Connector) — this feature extends the HTTP client from that feature
- `httpx` (already installed) — used for token fetch HTTP call
- `asyncio.Lock` (stdlib) — for concurrent token fetch safety

