# Tasks: Spectrum MCP Connector (Python POC)

**Input**: `specs/001-spectrum-mcp-connector/`
**Artifacts**: spec.md · plan.md · research.md · data-model.md · contracts/tools.md
**Constitution**: `.specify/memory/constitution.md` v1.0.0
**Date**: 2026-03-05
**Revision**: v2 — updated after plan, data-model, and contracts finalised; all analysis findings incorporated

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no shared dependencies)
- **[Story]**: User story — US1, US2, US3
- Exact file paths in every description

## Constitution Enforcement (active for this task list)

| Principle | Enforcement |
|-----------|-------------|
| I. Gateway-First | No task may register a 4th MCP tool. Every tool task explicitly confirms 3-tool surface. |
| II. Catalog-first | T016 (seed JSON) precedes every task that reads catalog data. |
| III. Stdio-only | No task introduces an HTTP server or `print()` to stdout in non-test code. |
| IV. Test-First | All test tasks appear **before** their implementation siblings in every phase. |
| V. YAGNI | No auth, caching, multi-tenancy, or dynamic reload tasks present. |

## Analysis Findings Resolved in This Revision

| Finding | Resolution |
|---------|-----------|
| I3 — `notes` missing from `ActionEntry` | T012 now includes `notes: str \| None = None` |
| I4 — `ActionCatalog` class had no own task | T013 (new) creates `connector/models/catalog.py` explicitly |
| I5 — `server.py` cross-phase deps undocumented | T031 and T040 carry explicit depends-on notes |
| C2 — policy-before-validation ordering untested | T033 includes mock/spy assertion requirement |
| IV ordering — T042 test was after T041 impl | Reordered: T042 (test) now precedes T041 (impl) |
| D1 — SC-001 said ≤ 6, FR-003 says exactly 3 | T021 and T047 verify **exactly 3** |
| gap — unrecognised `mapping.operation` untested | T036 covers this; T033b (new) adds unit test |

---

## Phase 1: Setup (Project Initialisation)

**Purpose**: Repository skeleton, `pyproject.toml`, tooling, and logging bootstrap. No business logic.

- [x] T001 Create full directory structure
- [x] T002 Create `pyproject.toml`
- [x] T003 [P] Create `.python-version`
- [x] T004 [P] Create `connector/__init__.py`, `connector/models/__init__.py`, `connector/services/__init__.py`, `connector/tools/__init__.py`
- [x] T005 [P] Create `tests/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`
- [x] T006 [P] Create `.gitignore`
- [x] T007 Create `connector/logging_config.py`

**Checkpoint**: `pip install -e ".[dev]"` succeeds; `python -m pytest --collect-only` runs with 0 import errors.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: All models, catalog infrastructure, policy stub, and error types. Every user story
depends on this phase. Nothing in Phase 3–5 may start until this phase is ✅.

**⚠️ CRITICAL BLOCK**: No user story work begins until `pytest tests/unit/` passes 100%.

### Tests — write first, verify RED before implementing

- [x] T008 Write failing unit tests for `ActionEntry` / `ActionExample` / `ActionMapping` in `tests/unit/test_models.py`:
  - Valid entry constructs without error
  - Missing `action_id` raises `ValueError`
  - Empty `keywords` list raises `ValueError`
  - Empty `examples` list raises `ValueError`
  - Empty `inputs_schema` dict raises `ValueError`
  - `notes` field accepts `None` and a string (finding I3)
  - `mapping.operation` not in `{"rest","graphql","mock"}` raises `ValueError`
  - `mapping` with `operation="rest"` but no `method`/`path` raises `ValueError`
- [x] T009 [P] Write failing unit tests for `ActionCatalog` in `tests/unit/test_catalog.py`:
  - `get(known_id)` returns the correct `ActionEntry`
  - `get(unknown_id)` returns `None`
  - `all()` returns all entries in insertion order
  - `size()` returns correct count
- [x] T010 [P] Write failing unit tests for catalog loading in `tests/unit/test_catalog_loader.py`:
  - Happy-path: loads valid JSON file, returns `ActionCatalog` with correct `size()`
  - Missing file: `sys.exit(1)` called, stderr contains filename
  - Malformed JSON: `sys.exit(1)` called, stderr contains parse error
  - Duplicate `action_id`: `sys.exit(1)` called, stderr names the duplicate ID
  - Missing required field in entry: `sys.exit(1)`, stderr names entry + field
- [x] T011 [P] Write failing unit tests for `PolicyContext` / `PolicyFilter` in `tests/unit/test_policy.py`:
  - Action in `allowed_packs` → `is_entitled` returns `True`
  - Action domain NOT in `allowed_packs` → `False`
  - `action_id` in `allowlist` but domain not in packs → `True` (allowlist overrides)
  - `action_id` in `denylist` → `False` (denylist beats allowlist — finding U1)
  - `action_id` in both `allowlist` AND `denylist` → `False` (denylist takes precedence)
- [x] T012 [P] Write failing unit tests for `StructuredError` in `tests/unit/test_errors.py`:
  - `to_dict()` produces `{"error": {"code": ..., "message": ..., "details": ...}}`
  - All four `ErrorCode` values round-trip through `to_dict()`
  - `details=None` → `"details"` key is `null` in output

### Implementation

- [x] T013 Create `connector/models/action_entry.py` — `ActionExample`, `ActionMapping`, and `ActionEntry` dataclasses; `__post_init__` validates all required fields and raises `ValueError` with descriptive message; `notes: str | None = None` field included (findings I3); makes T008 pass
- [x] T014 [P] Create `connector/models/catalog.py` — `ActionCatalog` class (not a dataclass) with `_entries: dict[str, ActionEntry]`; methods: `get(action_id) -> ActionEntry | None`, `all() -> list[ActionEntry]`, `size() -> int`; constructor accepts `list[ActionEntry]` (finding I4); makes T009 pass
- [x] T015 [P] Create `connector/models/scored_match.py` — `ScoredMatch` dataclass: `action_id`, `title`, `domain`, `confidence: float`, `description_snippet: str`
- [x] T016 [P] Create `connector/models/execute_result.py` — `ExecuteMetadata` dataclass (`duration_ms: int`); `ExecuteResult` dataclass (`action_id`, `result: dict | str`, `truncated: bool`, `metadata: ExecuteMetadata`); finding U4 resolved
- [x] T017 [P] Create `connector/models/errors.py` — `ErrorCode` string enum with values `NOT_FOUND`, `FORBIDDEN`, `VALIDATION_ERROR`, `UPSTREAM_ERROR`; `StructuredError` dataclass with `code: ErrorCode`, `message: str`, `details: dict | None`; `to_dict() -> dict` method; makes T012 pass
- [x] T018 Create `connector/catalog/actions.seed.json` — ≥ 10 entries across ≥ 2 domains (`addressing`, `geocoding`); every entry has all required fields per data-model.md catalog seed schema; `notes` field populated on ≥ 3 entries; ≥ 3 entries use `"operation": "mock"`; ≥ 1 entry uses `"operation": "rest"` (for http_client routing test); (Principle II — catalog seeded before any tool task)
- [x] T019 Create `connector/services/catalog_loader.py` — `load_catalog(path: str) -> ActionCatalog`; opens file, parses JSON, constructs `ActionEntry` objects (catching `ValueError` from `__post_init__`), detects duplicate `action_id`s, calls `sys.exit(1)` with descriptive stderr message on any failure; returns populated `ActionCatalog`; makes T010 pass
- [x] T020 Create `connector/models/policy_context.py` — `PolicyContext` dataclass (`allowed_packs: list[str]`, `allowlist: list[str]`, `denylist: list[str]`); `PolicyFilter` class with `is_entitled(action: ActionEntry, ctx: PolicyContext) -> bool` implementing denylist → allowlist → pack-check precedence; hardcoded POC stub; makes T011 pass

**Checkpoint**: `pytest tests/unit/` passes 100%. No server started yet.

---

## Phase 3: User Story 1 — Search for Spectrum Actions by Goal (Priority: P1) 🎯 MVP

**Goal**: `spectrum_actions_search` accepts a natural-language goal, returns 3–8 ranked,
policy-filtered `ScoredMatch` results with `confidence` scores and optional `followups`.

**Independent Test**: With server running, call `spectrum_actions_search {"goal": "validate a US address"}`;
verify 3–8 results each with `action_id`, `title`, `confidence`; no unentitled actions present;
`followups` non-empty when top confidence < 0.7.

### Tests ⚠️ Write first — verify RED before any implementation below

- [x] T021 [P] [US1] Write failing unit tests for `LexicalScorer` in `tests/unit/test_scorer.py`:
  - Keyword exact match returns `confidence > 0`
  - Title token match contributes to score
  - Description token match contributes to score
  - `domain_hint` matching action's domain boosts score by 1.5×
  - `domain_hint` not matching does not boost (multiplier = 1.0)
  - Goal with zero token overlap returns `confidence == 0.0`
  - All returned confidences are in [0.0, 1.0]
- [x] T022 [P] [US1] Write failing unit tests for `SearchService` in `tests/unit/test_search_service.py`:
  - Results sorted descending by `confidence`
  - `max_results=3` caps output at 3 (silent clamp from 8 → 3)
  - `max_results=10` silently clamped to 8
  - Unentitled actions absent from results (policy filter applied)
  - `followups` non-empty when top `confidence < 0.7`
  - `followups` non-empty when `matches` is empty
  - Empty goal string raises / returns `VALIDATION_ERROR`
- [x] T023 [P] [US1] Write failing integration tests for `spectrum_actions_search` in `tests/integration/test_search_tool.py`:
  - `tools/list` response contains **exactly 3** tools (SC-001; finding D1)
  - Valid goal returns 3–8 matches with correct shape (SC-003)
  - Policy-filtered tenant sees zero results for blocked domain (SC-004)
  - `domain_hint` causes domain-matching results to rank higher
  - Empty `goal` → `error.code == "VALIDATION_ERROR"` with `field: "goal"`
  - `max_results=2` silently treated as 3; `max_results=9` silently treated as 8

### Implementation

- [x] T024 [US1] Create `connector/models/search_result.py` — `SearchResult` dataclass: `matches: list[ScoredMatch]`, `followups: list[str]`
- [x] T025 [US1] Create `connector/services/scorer.py` — `ScorerProtocol` (structural `Protocol` with `score(goal: str, action: ActionEntry, domain_hint: str = "") -> float`); `LexicalScorer` implementing the protocol using token-overlap formula: `(kw_overlap*0.5 + title_overlap*0.3 + desc_overlap*0.2) * domain_boost`; clamp result to [0.0, 1.0]; include docstring documenting extension point (finding U3 / FR-007); makes T021 pass
- [x] T026 [US1] Create `connector/services/search_service.py` — `SearchService(catalog: ActionCatalog, scorer: ScorerProtocol, policy: PolicyFilter)`; method `search(goal: str, domain_hint: str, max_results: int, ctx: PolicyContext) -> SearchResult`; pipeline: validate goal → score all → policy-filter → sort desc → clamp to [3,8] → emit followups if top confidence < 0.7 or list empty; makes T022 pass
- [x] T027 [US1] Create `connector/tools/search_tool.py` — `@mcp.tool()` async handler for `spectrum_actions_search`; validates `goal` non-empty (returns `VALIDATION_ERROR` if blank); clamps `max_results` silently to [3,8]; delegates to `SearchService`; returns `SearchResult` as dict or `StructuredError.to_dict()`; zero `print()` to stdout (Principle III); confirms 3-tool surface (Principle I); makes T023 pass
- [x] T028 [US1] Create `connector/server.py` — instantiate `FastMCP("spectrum-mcp")`; import `search_tool` (live), stub `describe_tool` and `execute_tool` as empty `@mcp.tool()` handlers returning `{"status": "not_implemented"}`; `run()` function calls `mcp.run()` (stdio); all logging via `get_logger`; add assertion that `len(mcp.list_tools()) == 3` at module load

**Checkpoint**: `pytest tests/unit/ tests/integration/test_search_tool.py` — all pass (Green).
MVP demo: `spectrum_actions_search` works end-to-end. Stakeholder demo ready.

---

## Phase 4: User Story 2 — Describe a Specific Action (Priority: P2)

**Goal**: `spectrum_actions_describe` returns full `inputs_schema`, `examples`, and optional
`notes` for a given `action_id`; handles `NOT_FOUND` and `FORBIDDEN` with structured errors.

**Independent Test**: Call `spectrum_actions_describe {"action_id": "addr.validate"}`; verify
`inputs_schema`, `examples`, `notes` in response. Call with unknown id → `NOT_FOUND`. Call
with unentitled id → `FORBIDDEN`. (Depends on Phase 2 only — independent of US1/US3.)

### Tests ⚠️ Write first — verify RED before any implementation below

- [x] T029 [P] [US2] Write failing unit tests for `DescribeService` in `tests/unit/test_describe_service.py`:
  - Valid entitled `action_id` returns full `ActionEntry` (including `notes`)
  - Unknown `action_id` returns `StructuredError` with `code=NOT_FOUND`, `details={"action_id": ...}`
  - Unentitled `action_id` returns `StructuredError` with `code=FORBIDDEN`, `details={"action_id": ...}`
  - Policy check occurs **before** catalog lookup (spy: catalog.get not called when FORBIDDEN)
- [x] T030 [P] [US2] Write failing integration tests for `spectrum_actions_describe` in `tests/integration/test_describe_tool.py`:
  - Valid `action_id` response contains `inputs_schema`, `examples` (≥1), `notes` (string or null)
  - Unknown `action_id` → `error.code == "NOT_FOUND"`
  - Unentitled `action_id` → `error.code == "FORBIDDEN"`
  - Missing `action_id` param → `error.code == "VALIDATION_ERROR"` with `missing_fields: ["action_id"]`
  - `tools/list` still returns exactly 3 tools after describe is live

### Implementation

- [x] T031 [US2] Create `connector/services/describe_service.py` — `DescribeService(catalog: ActionCatalog, policy: PolicyFilter)`; method `describe(action_id: str, ctx: PolicyContext) -> ActionEntry | StructuredError`; policy check first (returns `FORBIDDEN` without touching catalog), then `catalog.get()` (returns `NOT_FOUND` if `None`); makes T029 pass
- [x] T032 [US2] Create `connector/tools/describe_tool.py` — `@mcp.tool()` async handler for `spectrum_actions_describe`; validates `action_id` non-empty; delegates to `DescribeService`; serialises `ActionEntry` to `{"action_id", "title", "domain", "description", "inputs_schema", "examples", "notes"}` dict; all errors via `StructuredError.to_dict()`; zero stdout logging; 3-tool surface confirmed; makes T030 pass
- [x] T033 [US2] Update `connector/server.py` — replace describe stub with live `describe_tool` import; re-assert `len(mcp.list_tools()) == 3` (depends on T028; Principle I cross-check)

**Checkpoint**: `pytest tests/unit/ tests/integration/test_describe_tool.py` — all pass.
`search → describe` two-step demo works end-to-end.

---

## Phase 5: User Story 3 — Execute a Spectrum Action (Priority: P3)

**Goal**: `spectrum_actions_execute` enforces policy, validates args against JSON Schema,
proxies to Spectrum API (or mock), summarises large payloads, and returns `ExecuteResult`.

**Independent Test**: Call `spectrum_actions_execute {"action_id": "addr.validate", "arguments": {"address": "1 Global View"}}`;
verify `ExecuteResult` with `truncated: false`. Call with unknown field → `VALIDATION_ERROR`
with `unknown_fields`. Call with unentitled id → `FORBIDDEN` and confirm no HTTP call made.

### Tests ⚠️ Write first — verify RED before any implementation below

- [x] T034 [P] [US3] Write failing unit tests for `SchemaValidator` in `tests/unit/test_schema_validator.py`:
  - Valid args matching schema → `ValidationResult(valid=True, unknown_fields=[], missing_fields=[], other_errors=[])`
  - Args with extra field `"foo"` → `unknown_fields=["foo"]`, `valid=False` (SC-005)
  - Args missing a required field → `missing_fields=["address"]`, `valid=False`
  - Args with type mismatch → `other_errors` non-empty, `valid=False`
  - Schema with no `required` and no extra fields → `valid=True`
- [x] T035 [P] [US3] Write failing unit tests for `ExecuteService` in `tests/unit/test_execute_service.py`:
  - **Policy-ordering (finding C2)**: when `PolicyFilter.is_entitled` returns `False`, `SchemaValidator.validate` is **never called** (assert via `unittest.mock.MagicMock` spy)
  - Entitled action + valid args + mock operation → returns `ExecuteResult(truncated=False)`
  - Entitled action + valid args + payload > 4096 bytes → `ExecuteResult(truncated=True)` with `_summary` key
  - Entitled action + unknown field → returns `StructuredError(code=VALIDATION_ERROR)` with `unknown_fields`
  - HTTP failure → returns `StructuredError(code=UPSTREAM_ERROR)`
  - Unrecognised `mapping.operation` value → `StructuredError(code=UPSTREAM_ERROR, details={"operation": ...})` (edge case gap from analysis)
- [x] T036 [P] [US3] Write failing integration tests for `spectrum_actions_execute` in `tests/integration/test_execute_tool.py`:
  - Full `search → describe → execute` flow completes using only 3 tools (SC-002)
  - FORBIDDEN tenant → `error.code == "FORBIDDEN"` without Spectrum API call (SC-004)
  - Unknown field in `arguments` → `error.code == "VALIDATION_ERROR"`, `details.unknown_fields` present (SC-005)
  - No response from any tool contains a Python traceback string (SC-006)
  - Capturing stdout during tool calls yields zero bytes (SC-007)
  - `tools/list` still returns exactly 3 tools

### Implementation

- [x] T037 [US3] Create `connector/services/schema_validator.py` — `ValidationResult` dataclass (`valid`, `unknown_fields`, `missing_fields`, `other_errors`); `SchemaValidator` class with `validate(arguments: dict, inputs_schema: dict) -> ValidationResult`; injects `"additionalProperties": false` into a copy of the schema before running `Draft7Validator`; separates unknown-field errors, missing-field errors, and other errors into distinct lists; makes T034 pass
- [x] T038 [US3] Create `connector/services/summariser.py` — `Summariser` with `summarise(payload: dict, threshold_bytes: int = 4096) -> tuple[dict, bool]`; measures `len(json.dumps(payload).encode())` against threshold; if exceeded, returns `{"_summary": "...", <first_list_key>: first_3_items}` and `True`; otherwise returns payload unchanged and `False`
- [x] T039 [US3] Create `connector/services/http_client.py` — `SpectrumHttpClient` with async `call(mapping: ActionMapping, arguments: dict) -> dict`; routes `"mock"` → returns hardcoded stub dict; routes `"rest"` → `httpx.AsyncClient(timeout=10.0)` POST/GET to `mapping.path`, no retry, wraps `HTTPStatusError` and `RequestError` as `UPSTREAM_ERROR`; routes `"graphql"` → `httpx` POST with `{"query": ..., "variables": arguments}`; raises `StructuredError(UPSTREAM_ERROR, details={"operation": value})` for unrecognised `operation` (edge case gap — analysis); zero stdout logging (Principle III)
- [x] T040 [US3] Create `connector/services/execute_service.py` — `ExecuteService(catalog, policy, validator, http_client, summariser)`; async `execute(action_id, arguments, ctx) -> ExecuteResult | StructuredError`; enforces **exact order**: (1) policy check → FORBIDDEN, (2) catalog lookup → NOT_FOUND, (3) schema validate → VALIDATION_ERROR, (4) http call → UPSTREAM_ERROR, (5) summarise, (6) return `ExecuteResult` with `duration_ms`; makes T035 pass
- [x] T041 [US3] Create `connector/tools/execute_tool.py` — `@mcp.tool()` async handler for `spectrum_actions_execute`; validates `action_id` non-empty and `arguments` is a dict; delegates to `ExecuteService`; wraps all uncaught exceptions in `StructuredError(UPSTREAM_ERROR)` — **no raw tracebacks ever returned** (SC-006); zero stdout logging; 3-tool surface confirmed; makes T036 pass
- [x] T042 [US3] Update `connector/server.py` — replace execute stub with live `execute_tool` import; re-assert `len(mcp.list_tools()) == 3`; add module-level `try/except` around catalog load that logs to stderr and calls `sys.exit(1)` (depends on T033; Principle I cross-check)

**Checkpoint**: `pytest tests/` — all pass. Full `search → describe → execute` demo end-to-end (SC-002 ✅).

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Startup hardening, entry point, README, and final validation. Depends on all stories.

### Tests ⚠️ Write first

- [x] T043 [P] Write failing integration tests for startup failure in `tests/integration/test_startup.py`:
  - Subprocess with missing `actions.seed.json` exits non-zero within 2 s (SC-008)
  - Subprocess with malformed JSON exits non-zero within 2 s
  - Subprocess with duplicate `action_id` exits non-zero within 2 s
  - Subprocess with entry missing required field exits non-zero within 2 s

### Implementation

- [x] T044 [P] Add field-level integrity validation to `connector/services/catalog_loader.py` — after constructing all `ActionEntry` objects, verify no entry has `notes=None` where `notes` is used as required (i.e. relax: optional is fine); confirm `len(entry.keywords) >= 1` and `len(entry.examples) >= 1` for every entry; log specific entry `action_id` and missing field to stderr then `sys.exit(1)`; makes T043 pass
- [x] T045 [P] Create `connector/__main__.py` — `from connector.server import run; run()` wrapped in `if __name__ == "__main__"`; all startup exceptions caught, logged to stderr via `get_logger`, then `sys.exit(1)`; ensures `python -m connector` works
- [x] T046 [P] Create `scripts/smoke_test.py` — programmatically connects to MCP server via subprocess + stdin/stdout pipe; sends `tools/list` request; asserts response contains **exactly 3** tool names matching `spectrum_actions_search`, `spectrum_actions_describe`, `spectrum_actions_execute`; exits 0 on pass, 1 on fail (SC-001; finding D1 — exactly 3, not ≤ 6)
- [x] T047 [P] Add `ScorerProtocol` extension-point docstring to `connector/services/scorer.py` — document that any class implementing `score(goal, action, domain_hint) -> float` can be passed to `SearchService`; include note on future `VectorScorer` swap-in (FR-007)
- [x] T048 Create `README.md` in repo root:
  - Prerequisites: Python 3.11+
  - Install: `pip install -e ".[dev]"`
  - Run: `python -m connector`
  - Example MCP client calls for all 3 tools with JSON payloads
  - Demo transcript: `search → describe → execute` flow
  - Architecture note: gateway model, 3-tool surface, Action Catalog
  - stderr-only logging note (Principle III)
- [x] T049 [P] Final validation: run `pytest tests/ -v --tb=short`; confirm 0 failures; grep stdout capture for any log lines (SC-007); run `scripts/smoke_test.py`; confirm all 8 success criteria SC-001–SC-008 can be checked off

**Checkpoint**: All 49 tasks complete. All 8 success criteria verified. Ready to demo.

---

## Dependencies & Execution Order

### Phase Dependencies

```
Phase 1 (Setup)
    └── Phase 2 (Foundational)  ← BLOCKS all user stories
            ├── Phase 3 (US1 Search)    ← MVP; deliver and demo first
            ├── Phase 4 (US2 Describe)  ← independent of US1/US3
            └── Phase 5 (US3 Execute)   ← independent of US1/US2
                    └── Phase 6 (Polish) ← depends on all three stories
```

### Cross-Phase `server.py` Dependencies (finding I5)

- T033 depends on T028 (describe replaces stub created in T028)
- T042 depends on T033 (execute replaces stub; T033 must have already removed describe stub)

### Within Each Story

1. Test tasks (Red) → verified failing
2. Model/dataclass tasks (where present)
3. Service tasks
4. Tool registration task
5. `server.py` update
6. Verify all tests Green

---

## Parallel Execution Examples

### Phase 2 — parallel batches

```
Batch A — write failing tests (all parallel):
  T008  tests/unit/test_models.py
  T009  tests/unit/test_catalog.py
  T010  tests/unit/test_catalog_loader.py
  T011  tests/unit/test_policy.py
  T012  tests/unit/test_errors.py

Batch B — implement models (parallel after Batch A):
  T013  connector/models/action_entry.py
  T014  connector/models/catalog.py          ← new explicit task (finding I4)
  T015  connector/models/scored_match.py
  T016  connector/models/execute_result.py
  T017  connector/models/errors.py

Sequential (depends on T013+T014):
  T018  connector/catalog/actions.seed.json  ← Catalog-first gate (Principle II)
  T019  connector/services/catalog_loader.py
  T020  connector/models/policy_context.py
```

### Phases 3 + 4 + 5 — inter-story parallelism

```
After Phase 2 complete:
  Developer A → Phase 3 (US1 Search)    T021–T028
  Developer B → Phase 4 (US2 Describe)  T029–T033
  Developer C → Phase 5 (US3 Execute)   T034–T042
```

---

## Implementation Strategy

### MVP First (US1 only)

1. Phase 1 → Phase 2 → Phase 3
2. `STOP & VALIDATE`: `spectrum_actions_search` works independently
3. Demo to stakeholders — gateway model proven

### Incremental Delivery

| Increment | Phases | Demo Capability |
|-----------|--------|-----------------|
| MVP | 1 + 2 + 3 | `search` live |
| +US2 | + Phase 4 | `search → describe` |
| +US3 | + Phase 5 | `search → describe → execute` (SC-002 ✅) |
| Final | + Phase 6 | Hardened, SC-001–SC-008 all verified |

---

## Task Count Summary

| Phase | Tasks | Story | Notes |
|-------|-------|-------|-------|
| 1 Setup | 7 (T001–T007) | — | T003–T006 parallel after T001 |
| 2 Foundational | 13 (T008–T020) | — | +2 vs v1: separate test files + explicit ActionCatalog task |
| 3 US1 Search | 8 (T021–T028) | US1 | MVP slice; T021–T023 parallel |
| 4 US2 Describe | 5 (T029–T033) | US2 | T029–T030 parallel |
| 5 US3 Execute | 9 (T034–T042) | US3 | +1 vs v1: unrecognised-operation edge case in T035/T039 |
| 6 Polish | 7 (T043–T049) | — | T043 test first; T044–T047, T049 parallel |
| **Total** | **49** | | +3 vs v1 (46) |

### Independent Test Criteria

| Story | Independent Test |
|-------|-----------------|
| US1 | `spectrum_actions_search` returns 3–8 ranked, policy-filtered results |
| US2 | `spectrum_actions_describe` returns full schema + examples; NOT_FOUND and FORBIDDEN correct |
| US3 | `spectrum_actions_execute` enforces policy-first order → validates → proxies mock → summarises |

