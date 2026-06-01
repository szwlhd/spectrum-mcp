# Feature Specification: HTTP Transport Mode & Docker Packaging

**Feature Branch**: `004-http-transport-docker`
**Created**: 2026-03-24
**Status**: Draft
**Input**: User description: "give the MCP server the ability to run in HTTP mode instead of only stdio so it can be hosted and run as a tool, maybe even create a docker file so we can create a container out of it"

## Objective

The Spectrum MCP Connector currently operates exclusively in **stdio** transport mode, which requires a
local process per AI client and cannot be shared across multiple callers or deployed as a hosted
service. This feature adds an **HTTP transport mode** so the connector can be run as a long-lived
network service accessible to many clients simultaneously, and provides a **Docker container image**
so it can be packaged, versioned, and deployed to any container-capable environment with no
additional setup.

All three MCP tools (`search`, `describe`, `execute`) must work identically in both transport modes.
Callers are transport-unaware — the tool contracts do not change.

## Target Users

- **Platform engineers / DevOps** who want to host one shared connector instance rather than
  running a separate process per developer workstation
- **AI agents and LLM clients** that connect to a remote hosted tool service instead of launching
  a local subprocess
- **Precisely customers** who wish to run the connector in a container platform (Kubernetes, ECS,
  Compose) alongside their Spectrum installation
- **Developers** who currently run the connector in stdio mode and need a frictionless path to keep
  doing so while HTTP mode is available as an option

## Non-Goals

- Changes to the three tool contracts (`search`, `describe`, `execute`)
- Multi-tenant isolation (each container instance targets one Spectrum server)
- OAuth2 / OIDC client authentication on the HTTP endpoint (API key is sufficient for V1)
- Horizontal auto-scaling or load-balanced multi-instance coordination
- A management UI or dashboard for the hosted service
- Changes to how the Spectrum session/token lifecycle works internally
- Windows container support (Linux containers only for V1)

## Assumptions

1. The `mcp` library (FastMCP) already ships with an HTTP transport option that can be selected
   at startup without changes to tool registration code.
2. Transport mode is selected once at startup via an environment variable; hot-switching between
   modes is out of scope.
3. In HTTP mode the server binds to `0.0.0.0` by default so it is reachable inside a container
   network; the host is configurable via environment variable.
4. A health check endpoint that returns a simple "alive" response is sufficient for container
   orchestration probes (no deep Spectrum connectivity check required for V1).
5. API key authentication for the HTTP endpoint (checked on every inbound request) is the
   minimum required security measure; the key is supplied via environment variable.
6. If no API key is configured and the server starts in HTTP mode, it logs a prominent warning
   but starts anyway, matching the existing pattern for missing credentials.
7. The existing `docker-compose.yml` nginx proxy continues to operate for Spectrum-side proxying;
   it is separate from the new connector container.
8. Python 3.11+ is available as a base container image layer; no additional system dependencies
   are required beyond what `pip install` provides.
9. All diagnostic output continues to go to stderr regardless of transport mode, keeping stdout
   clean for any internal framing.
10. The Dockerfile is a single-stage build suitable for development and production deployments
    (multi-stage optimisation is a future concern).

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Start Connector in HTTP Mode (Priority: P1)

A platform engineer wants to run the connector as a shared network service. They set a single
environment variable to switch to HTTP mode, start the process (or container), and AI clients
connect over the network instead of spawning a local subprocess.

**Why this priority**: This is the core capability of the feature. Without it nothing else is
possible. All other stories build on this one.

**Independent Test**: Can be fully tested by starting the connector with the HTTP transport env
var set, connecting an MCP client over HTTP, and verifying that all three tools return correct
responses — without a container or Docker in scope.

**Acceptance Scenarios**:

1. **Given** `MCP_TRANSPORT=http` is set, **When** the connector starts, **Then** it binds to the
   configured host and port and accepts HTTP connections (does not read from stdin).
2. **Given** the connector is running in HTTP mode, **When** an MCP client sends a `search` tool
   call, **Then** it receives the correct search results with the same schema as in stdio mode.
3. **Given** `MCP_TRANSPORT` is absent or set to `stdio`, **When** the connector starts, **Then**
   it behaves exactly as before (stdio transport, no HTTP listener).
4. **Given** `MCP_TRANSPORT=http` and `MCP_HTTP_PORT=9000`, **When** the connector starts, **Then**
   it listens on port 9000, not the default port.
5. **Given** the connector is running in HTTP mode, **When** a SIGTERM is received, **Then** it
   completes in-flight requests, invalidates the Spectrum session token, and exits cleanly.

---

### User Story 2 — Build and Run the Connector as a Docker Container (Priority: P2)

A DevOps engineer wants to package the connector into a Docker image, push it to a registry, and
run it in a Compose or Kubernetes environment. They run a standard `docker build` then `docker run`
with environment variables and the container is ready.

**Why this priority**: Container packaging is the primary deployment target for hosted HTTP mode.
Without a Dockerfile, operators must manage Python environments manually. This story delivers the
"run as a tool in the cloud" vision from the feature description.

**Independent Test**: Can be fully tested by running `docker build` against the repository, then
`docker run` with the required environment variables and verifying health check and tool call
responses, with no host Python environment involved.

**Acceptance Scenarios**:

1. **Given** the repository, **When** `docker build` is run, **Then** the image builds
   successfully with no manual steps beyond the command itself.
2. **Given** the built image and environment variables (`SPECTRUM_BASE_URL`, `SPECTRUM_USERNAME`,
   `SPECTRUM_PASSWORD`, `MCP_TRANSPORT=http`), **When** `docker run` is executed, **Then** the
   connector starts and is reachable on the exposed port within 30 seconds.
3. **Given** the container is running with wrong Spectrum credentials, **When** an execute call
   is made, **Then** the container returns a structured error response (same as non-container
   behaviour — no crash).
4. **Given** the running container, **When** `docker stop` is issued, **Then** the connector
   performs a graceful shutdown (Spectrum token invalidated, no abrupt termination of in-flight
   requests).
5. **Given** the container, **When** all required environment variables are passed in at runtime,
   **Then** no secrets are baked into the image itself.

---

### User Story 3 — HTTP Endpoint Access Control via API Key (Priority: P2)

A security-conscious operator wants to ensure that only authorised AI clients can call the hosted
connector. They configure an API key that every client must present on each request; requests
without the key are rejected before any tool logic executes.

**Why this priority**: An unauthenticated HTTP endpoint on a shared network is a meaningful risk.
This story is required before any real deployment. It is P2 (not P1) because it can be developed
and tested independently of story 1 and the feature is useful even without it in trusted networks.

**Independent Test**: Can be fully tested by starting the connector in HTTP mode with
`MCP_API_KEY=secret`, sending requests with and without the correct key, and verifying rejection
vs acceptance behaviour — no container required.

**Acceptance Scenarios**:

1. **Given** `MCP_API_KEY` is set, **When** a client sends a request with the correct
   `Authorization: Bearer {key}` header, **Then** the request is processed normally.
2. **Given** `MCP_API_KEY` is set, **When** a client sends a request with no auth header or the
   wrong key, **Then** the server responds with a 401 status and does not invoke any tool logic.
3. **Given** `MCP_API_KEY` is **not** set and `MCP_TRANSPORT=http`, **When** the connector starts,
   **Then** it logs a prominent warning that the endpoint is unauthenticated but starts successfully.
4. **Given** `MCP_TRANSPORT=stdio` (regardless of `MCP_API_KEY`), **When** the connector starts,
   **Then** API key logic is not activated (stdio has no HTTP listener).

---

### User Story 4 — Health Check Endpoint (Priority: P3)

An operator running the connector in a container orchestrator (Compose, Kubernetes) needs a
liveness probe to determine if the service is running and ready to accept connections.

**Why this priority**: Health checks are a quality-of-life concern for production deployments.
The service works without them; container orchestrators can fall back to process-alive checks.

**Independent Test**: Can be fully tested by starting the connector in HTTP mode and sending an
HTTP GET to the health endpoint, verifying a successful response is returned in under 500 ms.

**Acceptance Scenarios**:

1. **Given** the connector is running in HTTP mode, **When** an HTTP GET is sent to `/health`,
   **Then** the endpoint returns a success status code and a minimal JSON body within 500 ms.
2. **Given** the connector is running in HTTP mode, **When** the Spectrum backend is unreachable,
   **Then** the health endpoint still returns a success response (liveness, not readiness).
3. **Given** `MCP_TRANSPORT=stdio`, **When** the process is running, **Then** no `/health`
   endpoint is registered or accessible.

---

### Edge Cases

- **Port conflict**: If the configured HTTP port is already in use, the connector must fail to
  start with a clear error message identifying the port conflict; it must not silently bind to
  a different port.
- **Client disconnects mid-stream**: The connector must clean up connection state without crashing
  or leaking resources.
- **stdin input in HTTP mode**: HTTP mode ignores stdin entirely; unexpected stdin input must not
  cause errors or mode confusion.
- **Missing `SPECTRUM_BASE_URL`**: The connector starts (matching existing behaviour) and returns
  upstream errors on execute calls; it does not refuse to start due to this missing variable.
- **Privileged port in container**: If `MCP_HTTP_PORT` is set below 1024, the connector attempts
  to bind; if binding fails due to permissions, it exits with a clear error (no silent fallback).
- **Invalid `MCP_TRANSPORT` value**: If an unrecognised value is provided, the connector exits
  with a clear error message before attempting to start.

---

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The connector MUST support a `MCP_TRANSPORT` environment variable accepting `stdio`
  (default) or `http`; the selected value determines transport at startup and cannot be changed
  while the process is running.
- **FR-002**: When `MCP_TRANSPORT=http`, the connector MUST start an HTTP server implementing the
  MCP protocol, making all three tools (`search`, `describe`, `execute`) accessible over the
  network.
- **FR-003**: When `MCP_TRANSPORT=http`, the connector MUST bind to the host specified by
  `MCP_HTTP_HOST` (default `0.0.0.0`) and the port specified by `MCP_HTTP_PORT` (default `8000`).
- **FR-004**: When `MCP_TRANSPORT=http` and `MCP_API_KEY` is set, the connector MUST reject any
  inbound request that does not present the correct key in an `Authorization: Bearer` header with
  a 401 response before executing any tool logic.
- **FR-005**: When `MCP_TRANSPORT=http` and `MCP_API_KEY` is **not** set, the connector MUST log
  a warning at startup and accept all inbound requests without authentication.
- **FR-006**: When `MCP_TRANSPORT=http`, the connector MUST expose a `/health` endpoint that
  returns a 200 status and minimal JSON payload within 500 ms under normal load.
- **FR-007**: All three MCP tools MUST return identical results regardless of transport mode;
  tool input/output contracts must not differ between stdio and HTTP.
- **FR-008**: All diagnostic and operational log output MUST continue to go to stderr in both
  transport modes; no log content may appear on stdout.
- **FR-009**: A `Dockerfile` MUST exist in the repository root that builds a self-contained
  image for the connector requiring only environment variable configuration at runtime.
- **FR-010**: The Dockerfile MUST NOT bake any secrets (credentials, API keys, tokens) into the
  image at build time; all sensitive values MUST be supplied as runtime environment variables.
- **FR-011**: The Docker image MUST declare the port defined by `MCP_HTTP_PORT` (default `8000`)
  so container orchestrators can map it to a host port.
- **FR-012**: When `MCP_TRANSPORT=http`, graceful shutdown on SIGTERM MUST complete in-flight
  requests, invalidate the Spectrum session token, and exit with code 0.
- **FR-013**: When `MCP_TRANSPORT` is absent or set to `stdio`, the connector MUST behave
  identically to the pre-feature implementation with no regressions.
- **FR-014**: An invalid `MCP_TRANSPORT` value MUST cause the connector to exit with code 1 and
  a message naming the invalid value and the accepted values.

### Key Entities

- **Transport Mode**: A startup-time selection (`stdio` | `http`) that determines how the MCP
  server accepts connections. Immutable after process start.
- **HTTP Listener**: The network endpoint (host + port) the server binds to when in HTTP mode.
  Configured entirely via environment variables.
- **API Key**: An opaque secret string that clients present to authenticate HTTP requests.
  Supplied via environment variable; never stored in the image or logged.
- **Health Endpoint**: A lightweight, always-available probe registered by the HTTP server.
  Returns a fixed JSON payload confirming the server is alive.
- **Container Image**: The packaged, runnable artefact produced by the Dockerfile. Accepts all
  existing connector environment variables plus the new HTTP-mode variables.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Operators can switch the connector between stdio and HTTP mode by changing a single
  environment variable with no code modifications required.
- **SC-002**: At least 5 concurrent AI clients can connect to the HTTP-mode connector
  simultaneously and receive correct tool responses without errors or timeouts.
- **SC-003**: The Docker image builds successfully from a clean checkout in under 3 minutes on a
  standard developer machine.
- **SC-004**: A container started from the image is ready to accept tool calls within 30 seconds
  of `docker run`.
- **SC-005**: The health check endpoint responds in under 500 ms under normal (non-overloaded)
  conditions.
- **SC-006**: Requests without a valid API key are rejected with a 401 response in under 100 ms
  (before any tool logic or Spectrum network call is made).
- **SC-007**: The stdio transport mode passes all pre-existing tests unchanged after HTTP mode
  is added — zero regressions measured by the existing test suite.
- **SC-008**: No secrets are present in the built Docker image layers when inspected with image
  analysis tooling.

