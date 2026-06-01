<!--
SYNC IMPACT REPORT
==================
Version change: (none) → 1.0.0  (initial ratification)
Modified principles: N/A – first write
Added sections:
  - Core Principles (I–V)
  - Tech Stack
  - Development Workflow
  - Governance
Removed sections: N/A
Templates updated:
  ✅ .specify/templates/plan-template.md  – Constitution Check gates aligned
  ✅ .specify/templates/spec-template.md  – Catalog-first note added to Requirements
  ✅ .specify/templates/tasks-template.md – Test-First and catalog task types noted
Deferred items: None
-->

# Spectrum MCP Constitution

## Core Principles

### I. Gateway-First (NON-NEGOTIABLE)

The MCP server MUST expose exactly 3 tools at all times:
`spectrum_actions_search`, `spectrum_actions_describe`, `spectrum_actions_execute`.

- Adding new Spectrum APIs or capabilities MUST NOT result in new MCP tool registrations.
- The 3-tool surface is frozen for the lifetime of this POC and beyond unless a MAJOR
  constitution amendment is ratified.
- Any agent or PR that registers a 4th tool is automatically non-compliant.

### II. Catalog-as-Source-of-Truth (NON-NEGOTIABLE)

Every discoverable capability MUST be declared as an entry in the seeded Action Catalog
(`connector/catalog/actions.seed.json`).

- No action logic, HTTP routing, parameter schema, or example payload MAY exist outside
  the catalog file.
- The catalog is the single authoritative source for what the server can do, what inputs
  it accepts, and how it maps to a backend operation.
- Required fields per entry: `action_id`, `domain`, `title`, `description`, `keywords`,
  `inputs_schema` (JSON Schema), `examples` (≥ 1), `mapping` (`operation`, `method`,
  `path` or `opName`).

### III. Stdio Transport (NON-NEGOTIABLE for POC)

The server MUST communicate exclusively over stdio using JSON-RPC.

- No HTTP server, TCP socket, WebSocket, or REST endpoint is permitted in POC scope.
- All MCP input arrives on **stdin**; all MCP output goes to **stdout**.
- Logs and diagnostics MUST go to **stderr** only — stdout is reserved for JSON-RPC frames.
- This constraint exists to keep the POC zero-dependency on networking infrastructure and
  trivially runnable in any local environment.

### IV. Test-First (NON-NEGOTIABLE)

TDD is mandatory across the entire codebase.

- Tests MUST be written and reviewed **before** implementation begins (Red phase first).
- Each Action Catalog entry MUST have at least one integration test that exercises the
  full `search → describe → execute` path end-to-end.
- The Red-Green-Refactor cycle is strictly enforced; no implementation task may begin
  without a corresponding failing test.
- Policy filtering (entitlement, allowlist/denylist) and input validation (JSON Schema
  rejection of unknown fields) MUST be covered by automated tests.

### V. POC Simplicity (YAGNI)

Until the gateway model is validated at 100+ catalog entries, the following are
explicitly **out of scope**:

- Authentication or OAuth flows of any kind
- Multi-tenancy or per-tenant isolation beyond a stub policy filter
- Response caching or memoization
- HTTP transport or any network-exposed server mode
- Dynamic catalog reload at runtime (`list_changed` reliance)
- UI, portal, or management plane

Complexity MUST be justified against the POC success criteria. Any deviation requires a
constitution amendment and documented rationale in a Complexity Tracking table.

## Tech Stack

| Concern | Choice |
|---|---|
| Language | Python 3.11+ |
| MCP transport | `mcp` SDK — stdio mode |
| Action Catalog | Seeded JSON file at `connector/catalog/actions.seed.json` |
| Input validation | `jsonschema` (JSON Schema Draft-07) |
| Testing | `pytest` + `pytest-asyncio` |
| Persistence | None — catalog is file-based and read-only at runtime |
| Web framework | None |

## Development Workflow

1. **Catalog-first design**: Every feature MUST begin with a catalog entry definition.
   No implementation task may be created for an action that does not have a complete
   catalog entry (all required fields populated).

2. **Constitution Check gate**: The Constitution Check section of every `plan.md` MUST
   pass all five principle gates before Phase 0 research begins. A plan with unresolved
   gate violations MUST NOT proceed to implementation.

3. **Feature branches**: All work MUST happen on a feature branch. PRs MUST reference
   the `action_id`(s) affected.

4. **No new tool registrations**: Registering a new MCP tool name requires a MAJOR
   constitution amendment. This is a hard stop — not a code review comment.

5. **Logging discipline**: Every new code path MUST route diagnostic output to `stderr`.
   Any `print()` to stdout in non-test code is a constitution violation.

## Governance

This constitution supersedes all other project practices, guidelines, and conventions.
Where a conflict exists, this document wins.

**Amendment procedure**:
- **MAJOR** (x.0.0): Principle removal, redefinition, or addition of a new NON-NEGOTIABLE
  constraint. Requires explicit team ratification and a migration plan.
- **MINOR** (x.y.0): New principle or section added; existing principles materially
  expanded. Requires documented rationale.
- **PATCH** (x.y.z): Clarifications, wording improvements, typo fixes, non-semantic
  refinements.

**Compliance**:
- All PRs MUST verify Gateway-First (Principle I) and Catalog-as-Source-of-Truth
  (Principle II) compliance before merge.
- Reviewers MUST reject any PR that adds a 4th MCP tool or places action logic outside
  the catalog file, regardless of other quality signals.
- The constitution file at `.specify/memory/constitution.md` is the runtime reference for
  all development guidance.

**Version**: 1.0.0 | **Ratified**: 2026-03-05 | **Last Amended**: 2026-03-05
