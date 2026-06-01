# Implementation Plan: Spectrum MCP Connector (Python POC)

**Branch**: `001-spectrum-mcp-connector` | **Date**: 2026-03-05 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `specs/001-spectrum-mcp-connector/spec.md`

---

## Summary

Build a Python 3.11 MCP server that exposes exactly 3 stable tools
(`spectrum_actions_search`, `spectrum_actions_describe`, `spectrum_actions_execute`) over
stdio transport. An internal Action Catalog (seeded JSON) drives all discovery and
execution. The architecture proves the gateway model can scale to 100+ Spectrum APIs
without growing the MCP tool surface. The POC uses a lexical scorer, a stub policy
filter, and `mock`-mapped catalog entries so the full `search → describe → execute` flow
works without a live Spectrum backend.

---

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: `mcp>=1.26.0` (FastMCP / stdio), `jsonschema>=4.23.0` (Draft-07), `httpx>=0.28.0` (async HTTP)
**Storage**: File-based — `connector/catalog/actions.seed.json` (read-only at runtime); no database
**Testing**: `pytest>=8.0` + `pytest-asyncio>=1.3.0` (`asyncio_mode = "auto"`)
**Target Platform**: macOS / Linux — any environment with Python 3.11+; zero network dependencies for POC (mock transport)
**Project Type**: MCP server (stdio daemon)
**Performance Goals**: Startup < 2 s (SC-008); search latency < 100 ms for lexical scorer against ≤ 500 catalog entries
**Constraints**: stdout reserved for JSON-RPC frames (no print/logging to stdout); no HTTP server; no auth
**Scale/Scope**: POC — ≥ 10 seed catalog entries across ≥ 2 domains; validated at exactly 3 MCP tools

---

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design.*

| # | Principle | Gate Question | Status |
|---|-----------|---------------|--------|
| I | Gateway-First | Does this feature register any MCP tool beyond `spectrum_actions_search`, `.describe`, `.execute`? | ✅ Pass — exactly 3 tools registered |
| II | Catalog-as-Source-of-Truth | Is every new action/capability declared in `connector/catalog/actions.seed.json` before implementation tasks are created? | ✅ Pass — T016 seeds catalog before any tool task |
| III | Stdio Transport | Does any new code open an HTTP server, socket, or write diagnostics to stdout? | ✅ Pass — `FastMCP.run()` stdio only; logging to stderr |
| IV | Test-First | Are failing tests written and reviewed before any implementation task begins? | ✅ Pass — test tasks precede all implementation tasks in every phase |
| V | POC Simplicity | Does this feature introduce auth, caching, multi-tenancy, HTTP transport, or dynamic catalog reload? | ✅ Pass — none present; stub policy only |

**Post-design re-check**: ✅ All 5 gates pass after data model and contracts are finalised.

---

## Project Structure

### Documentation (this feature)

```text
specs/001-spectrum-mcp-connector/
├── spec.md          ✅ written
├── plan.md          ✅ this file
├── research.md      ✅ written
├── data-model.md    ✅ written
├── contracts/
│   └── tools.md     ✅ written (3 MCP tool contracts)
└── tasks.md         ✅ written (46 tasks, T001–T047)
```

### Source Code (repository root)

```text
connector/
├── __init__.py
├── __main__.py                    # python -m connector entry point
├── server.py                      # FastMCP instance + 3-tool registration
├── logging_config.py              # stderr-only logging setup
├── catalog/
│   └── actions.seed.json          # ≥ 10 entries, ≥ 2 domains
├── models/
│   ├── __init__.py
│   ├── action_entry.py            # ActionEntry, ActionExample, ActionMapping
│   ├── catalog.py                 # ActionCatalog (get, all, size)
│   ├── scored_match.py            # ScoredMatch
│   ├── search_result.py           # SearchResult
│   ├── execute_result.py          # ExecuteResult, ExecuteMetadata
│   ├── policy_context.py          # PolicyContext, PolicyFilter
│   └── errors.py                  # StructuredError, ErrorCode
├── services/
│   ├── __init__.py
│   ├── catalog_loader.py          # load_catalog(path) -> ActionCatalog
│   ├── scorer.py                  # ScorerProtocol, LexicalScorer
│   ├── search_service.py          # SearchService
│   ├── describe_service.py        # DescribeService
│   ├── schema_validator.py        # SchemaValidator, ValidationResult
│   ├── execute_service.py         # ExecuteService
│   ├── http_client.py             # SpectrumHttpClient (rest/graphql/mock)
│   └── summariser.py              # Summariser (4096-byte threshold)
└── tools/
    ├── __init__.py
    ├── search_tool.py             # registers spectrum_actions_search
    ├── describe_tool.py           # registers spectrum_actions_describe
    └── execute_tool.py            # registers spectrum_actions_execute

tests/
├── __init__.py
├── unit/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_catalog.py
│   ├── test_policy.py
│   ├── test_errors.py
│   ├── test_scorer.py
│   ├── test_search_service.py
│   ├── test_describe_service.py
│   ├── test_schema_validator.py
│   └── test_execute_service.py
└── integration/
    ├── __init__.py
    ├── test_search_tool.py
    ├── test_describe_tool.py
    ├── test_execute_tool.py
    └── test_startup.py

pyproject.toml
.python-version                    # pinned to 3.11
.gitignore
README.md
```

**Structure Decision**: Single-project layout. `connector/` is the top-level Python
package. No `src/` wrapper needed — the package is not published to PyPI in POC scope.
The `tools/` layer wraps `FastMCP` tool registration and delegates to `services/`.
The `services/` layer contains all business logic and is fully testable without MCP.
The `models/` layer contains pure dataclasses — no I/O, no framework imports.

---

## Architecture Decisions

### 1. FastMCP over low-level Server

`FastMCP` from `mcp.server.fastmcp` is used for tool registration. Tools are registered
as decorated async functions. `FastMCP.run()` defaults to stdio. This reduces boilerplate
and keeps `server.py` under 50 lines.

The low-level `mcp.server.Server` is not used — `FastMCP` is sufficient for the POC and
the input schemas are validated inside handlers via `jsonschema` anyway.

### 2. Three-layer separation (models / services / tools)

- **models/**: Pure dataclasses. Zero external imports beyond stdlib. Independently
  testable with no mocking.
- **services/**: Business logic. Imports models and stdlib. Can be tested with real
  model objects — no MCP dependency in tests.
- **tools/**: MCP adapter layer. Imports `FastMCP` and services. Integration tests
  exercise this layer via the live server.

This separation means 90%+ of the test suite runs without starting an MCP server.

### 3. Lexical scorer with ScorerProtocol extension point

`LexicalScorer` implements `ScorerProtocol` using token-overlap scoring:

```
confidence = (keyword_overlap * 0.5 + title_overlap * 0.3 + desc_overlap * 0.2) * domain_boost
```

`domain_boost = 1.5` when `action.domain == domain_hint`, else `1.0`. Score clamped to
[0.0, 1.0]. A future `VectorScorer` need only implement `ScorerProtocol.score()` — no
tool contract changes required (FR-007).

### 4. PolicyFilter precedence: denylist > allowlist > pack

```python
def is_entitled(action: ActionEntry, ctx: PolicyContext) -> bool:
    if action.action_id in ctx.denylist:       return False   # denylist wins
    if action.action_id in ctx.allowlist:      return True    # allowlist overrides pack
    return action.domain in ctx.allowed_packs                 # default: pack check
```

Hardcoded `PolicyContext` stub for POC. Interface supports injection post-POC.

### 5. Execution order in ExecuteService (non-negotiable)

```
policy_check → schema_validate → http_call → summarise → return
```

`SchemaValidator` is NEVER called when `is_entitled` returns False. This is verified by
a mock/spy assertion in `test_execute_service.py` (resolves analysis finding C2).

### 6. Summariser threshold: 4 096 bytes

`json.dumps(payload)` byte length > 4 096 triggers summarisation. Returns a `_summary`
string + the first 3 items of any list value. `truncated: True` flagged in
`ExecuteResult` (resolves analysis finding A1).

### 7. Startup fail-fast

`load_catalog()` calls `sys.exit(1)` (with stderr message) on:
- File not found
- JSON parse error
- Duplicate `action_id`
- Any entry missing a required field

Server MUST NOT start in a degraded state (SC-008, FR-001).

---

## Phase 0 Research Summary

*All NEEDS CLARIFICATION resolved. See [research.md](research.md) for full decisions.*

| Topic | Decision |
|-------|----------|
| MCP SDK pattern | `FastMCP` + `@mcp.tool()` decorator; `mcp>=1.26.0` |
| Tool name format | Dotted names (`spectrum_actions_search`) are valid in MCP spec |
| JSON Schema validation | `jsonschema` Draft7Validator; `additionalProperties: false` injected at validate time |
| HTTP client | `httpx.AsyncClient`, 10 s timeout, no retry |
| Test runner | `pytest-asyncio>=1.3.0` with `asyncio_mode = "auto"` |
| `max_results` out-of-range | Silent clamp to [3, 8] |
| Followups threshold | Confidence < 0.7 |
| Summariser threshold | 4 096 bytes |
| Policy conflict | Denylist takes precedence over allowlist |
| `notes` field | Added to `ActionEntry` as `str \| None = None` |

---

## Phase 1 Design Summary

*See [data-model.md](data-model.md) and [contracts/tools.md](contracts/tools.md).*

**Entities**: `ActionEntry`, `ActionExample`, `ActionMapping`, `ActionCatalog`,
`ScoredMatch`, `SearchResult`, `PolicyContext`, `StructuredError`, `ErrorCode`,
`ExecuteResult`, `ExecuteMetadata`, `ValidationResult`

**Service interfaces**: `ScorerProtocol`, `PolicyFilter`, `SchemaValidator`, `Summariser`,
`SpectrumHttpClient`

**MCP tool contracts**: 3 tools fully specified with input/output JSON Schema, all error
codes, and execution order constraint for `execute`.

---

## Complexity Tracking

> No constitution violations detected. This section is empty.

---

## Dependency Reference

```toml
[project]
name = "spectrum-mcp"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "mcp>=1.26.0",
    "jsonschema>=4.23.0",
    "httpx>=0.28.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=1.3.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

