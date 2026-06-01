# Feature Specification: Spectrum MCP Connector (Python POC)

**Feature Branch**: `001-spectrum-mcp-connector`
**Created**: 2026-03-05
**Status**: Draft
**Input**: User description: "Build a Python MCP server (stdio-first) that exposes Precisely Spectrum Platform capabilities using a gateway model instead of 1:1 endpoint tools."

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Search for Spectrum Actions by Goal (Priority: P1)

A Precisely engineer or customer agent has a goal in natural language (e.g. "validate a US address") and
wants to discover which Spectrum actions can fulfil it, without knowing the catalog upfront.

**Why this priority**: This is the entry point of every agent interaction. Without search, describe and
execute are unreachable. It is also the core proof that the gateway model scales — one tool surfaces the
full catalog.

**Independent Test**: Run the MCP server, call `spectrum_actions_search` with `goal: "validate a US address"`,
and verify it returns 3–8 ranked matches with confidence scores, without the caller knowing any `action_id`
in advance.

**Acceptance Scenarios**:

1. **Given** a running MCP server with a seeded catalog, **When** a client calls `spectrum_actions_search`
   with `goal: "validate a US address"`, **Then** the response contains 3–8 matches, each with `action_id`,
   `title`, `confidence`, and at least one `followup` hint when confidence is below 0.7.
2. **Given** the same server, **When** `domain_hint: "addressing"` is also provided, **Then** results are
   filtered/boosted to addressing-domain actions before non-addressing ones.
3. **Given** a tenant whose policy does not include the `addressing` pack, **When** the same search is run,
   **Then** addressing actions are absent from results (policy filter applied silently).
4. **Given** `max_results: 3` is specified, **Then** no more than 3 results are returned.
5. **Given** a `goal` that matches nothing in the catalog, **Then** the response returns an empty matches
   list and at least one `followup` suggestion.

---

### User Story 2 — Describe a Specific Action (Priority: P2)

A client has an `action_id` from a previous search (or from prior knowledge) and needs the full input
schema, examples, and notes before constructing a call.

**Why this priority**: Describe is the second step of the `search → describe → execute` demo flow and
makes the connector self-documenting — agents don't need out-of-band documentation.

**Independent Test**: Call `spectrum_actions_describe` with a known `action_id` from the seed catalog and
verify the response contains `inputs_schema`, at least one `example`, and any `notes`.

**Acceptance Scenarios**:

1. **Given** a valid `action_id` that exists in the catalog, **When** `spectrum_actions_describe` is called,
   **Then** the response contains `inputs_schema` (full JSON Schema), `examples` (≥ 1), and optional `notes`.
2. **Given** an `action_id` that does not exist in the catalog, **Then** the response is a structured error
   `{code: "NOT_FOUND", message: "...", details: {...}}`.
3. **Given** an `action_id` the tenant is not entitled to, **Then** the response is a structured error
   `{code: "FORBIDDEN", message: "...", details: {...}}`.

---

### User Story 3 — Execute a Spectrum Action (Priority: P3)

A client provides an `action_id` and validated arguments, and the server proxies the call to the Spectrum
HTTP API, returning a concise result.

**Why this priority**: Execution is the terminal step of the demo flow and proves the gateway can reach live
(or mock) Spectrum APIs. It is P3 because search and describe can be demonstrated without a live backend;
execute requires the HTTP mapping layer.

**Independent Test**: Call `spectrum_actions_execute` with the `action_id` for an address-validation action
and a valid argument payload; verify the response contains a result summary, not the raw HTTP response body.
For the POC the mapping can route to a `mock` operation.

**Acceptance Scenarios**:

1. **Given** a valid `action_id` and arguments that conform to `inputs_schema`, **When**
   `spectrum_actions_execute` is called, **Then** the server proxies the request (or mock), returns a
   concise result, and logs to stderr only.
2. **Given** arguments containing an **unknown field** not in `inputs_schema`, **Then** execution is rejected
   with `{code: "VALIDATION_ERROR", message: "...", details: {unknown_fields: [...]}}`.
3. **Given** a **missing required field**, **Then** execution is rejected with
   `{code: "VALIDATION_ERROR", message: "...", details: {missing_fields: [...]}}`.
4. **Given** a tenant not entitled to the action, **Then** execution returns
   `{code: "FORBIDDEN", message: "...", details: {...}}` without calling the Spectrum API.
5. **Given** the Spectrum API returns a large payload (> threshold), **Then** the response is summarised
   and a `truncated: true` flag is included.
6. **Given** the Spectrum API is unreachable, **Then** a structured `{code: "UPSTREAM_ERROR", ...}` is
   returned; no raw stack trace leaks to the client.

---

### Edge Cases

- What happens when `goal` is an empty string or whitespace-only? → Structured `VALIDATION_ERROR`.
- What happens when the catalog JSON file is missing or malformed at startup? → Server MUST fail fast with
  a clear stderr message and non-zero exit; it MUST NOT start in a degraded state.
- What happens when two catalog entries have identical `action_id` values? → Server MUST fail fast at
  catalog load; duplicate IDs are a catalog integrity violation.
- What happens when `max_results` is outside the allowed range (< 3 or > 8)? → Clamp silently or return
  `VALIDATION_ERROR`; chosen behaviour MUST be documented in the catalog contract.
- What happens when a `mapping.operation` value is unrecognised? → `UPSTREAM_ERROR` with details;
  never a Python traceback on stdout.

---

## Requirements *(mandatory)*

### Functional Requirements

<!--
  CATALOG-FIRST (Constitution Principle II): Before writing FR entries for any new
  action, confirm a complete catalog entry exists in connector/catalog/actions.seed.json.
  No implementation requirement may be written for an action not declared in the catalog.
-->

- **FR-001**: The server MUST load the Action Catalog from
  `connector/catalog/actions.seed.json` at startup and fail fast if the file is absent or
  malformed.
- **FR-002**: Each catalog entry MUST contain: `action_id`, `domain`, `title`,
  `description`, `keywords`, `inputs_schema` (JSON Schema Draft-07), `examples` (≥ 1),
  and `mapping` (`operation`, `method`, `path` or `opName`).
- **FR-003**: The server MUST expose exactly 3 MCP tools: `spectrum_actions_search`,
  `spectrum_actions_describe`, `spectrum_actions_execute`. No additional tools are
  permitted (Constitution Principle I).
- **FR-004**: The server MUST default to stdio transport; no HTTP server or socket
  listener may be started (Constitution Principle III).
- **FR-005**: `spectrum_actions_search` MUST accept `goal` (required string),
  `domain_hint` (optional string), and `max_results` (optional integer, default 6, range
  3–8) and return ranked matches with per-match `confidence` scores.
- **FR-006**: `spectrum_actions_search` MUST apply a policy filter (pack entitlement +
  allowlist/denylist) before returning results; unentitled actions MUST be silently
  omitted from results.
- **FR-007**: `spectrum_actions_search` scoring MUST use at minimum a lexical match
  against `keywords`, `title`, and `description`; the scoring interface MUST be
  structured to allow a vector/semantic scorer to be swapped in without changing the
  tool contract.
- **FR-008**: `spectrum_actions_describe` MUST accept `action_id` and return
  `inputs_schema`, `examples`, and optional `notes` for that action.
- **FR-009**: `spectrum_actions_execute` MUST validate `arguments` against the action's
  `inputs_schema` (Draft-07) and reject calls with unknown fields or missing required
  fields before proxying to any backend.
- **FR-010**: `spectrum_actions_execute` MUST enforce policy (forbidden if not entitled)
  before validation and before any HTTP call to Spectrum APIs.
- **FR-011**: `spectrum_actions_execute` MUST summarise large response payloads and
  include a `truncated: true` flag when summarisation occurs.
- **FR-012**: All error responses MUST use the structured format
  `{code, message, details}` with stable, documented `code` values.
- **FR-013**: All diagnostic logging MUST go to `stderr`; `stdout` is reserved for
  JSON-RPC frames only. Any `print()` to stdout in non-test code is a constitution
  violation (Principle III).
- **FR-014**: The POC MUST NOT implement production-grade auth, OAuth, multi-tenancy,
  response caching, or dynamic catalog reload (Constitution Principle V).

### Key Entities

- **ActionEntry**: Represents one capability in the catalog. Fields: `action_id`
  (unique string key), `domain` (string), `title` (string), `description` (string),
  `keywords` (list of strings), `inputs_schema` (JSON Schema object), `examples` (list
  of `{input, output}` pairs), `mapping` (`operation`, `method`, `path`/`opName`).
- **ActionCatalog**: The in-memory registry loaded from `actions.seed.json`. Owns
  lookup-by-id and search-candidate retrieval. Single instance per server process.
- **ScoredMatch**: The result of a search score pass. Fields: `action_id`, `title`,
  `domain`, `confidence` (float 0–1), `description_snippet`.
- **PolicyContext**: Stub representing tenant entitlements. Fields: `allowed_packs`
  (list), `allowlist` (list of `action_id`), `denylist` (list of `action_id`). Hardcoded
  for POC; interface must allow replacement with a real policy provider.
- **StructuredError**: Canonical error envelope returned by all three tools.
  Fields: `code` (string enum), `message` (string), `details` (object, optional).
- **ExecuteResult**: Wrapper around a Spectrum API response. Fields: `action_id`,
  `result` (object or string summary), `truncated` (bool), `metadata` (timing, etc.).

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Running server locally exposes ≤ 6 MCP tools (hard limit; POC target is
  exactly 3). Verified by calling MCP `tools/list` and counting entries.
- **SC-002**: End-to-end demo flow `search → describe → execute` completes successfully
  using only the 3 exposed tools and a mock Spectrum backend.
- **SC-003**: `spectrum_actions_search` returns between 3 and 8 ranked results (never
  the full catalog) for any well-formed `goal` input against a catalog of ≥ 10 entries.
- **SC-004**: Policy filtering verified: a tenant without an entitled pack receives zero
  results for that pack's actions in `search`, and `execute` returns `FORBIDDEN` without
  calling the Spectrum API.
- **SC-005**: `spectrum_actions_execute` rejects a call with an unknown field with
  `VALIDATION_ERROR` and lists the offending fields in `details.unknown_fields`.
- **SC-006**: No JSON-RPC response (success or error) from any tool contains a Python
  traceback or raw exception string.
- **SC-007**: Grep of stdout during any demo run returns zero log lines; all diagnostics
  are on stderr.
- **SC-008**: Startup with a missing or malformed `actions.seed.json` exits with a
  non-zero code and a human-readable stderr message within 2 seconds.

