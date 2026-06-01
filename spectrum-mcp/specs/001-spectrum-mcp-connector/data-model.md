# Data Model: Spectrum MCP Connector (Python POC)

**Feature**: `001-spectrum-mcp-connector`
**Date**: 2026-03-05
**Source**: `spec.md` Key Entities + FR-002, FR-005, FR-008, FR-011, FR-012 + research.md resolutions

---

## Entity Map

```
ActionCatalog
    └── 1..* ActionEntry
                ├── inputs_schema (JSON Schema object)
                ├── examples: list[ActionExample]
                └── mapping: ActionMapping

PolicyContext
    ├── allowed_packs: list[str]
    ├── allowlist: list[action_id]
    └── denylist: list[action_id]
    │
    └── PolicyFilter.is_entitled(ActionEntry, PolicyContext) -> bool

SearchService
    ├── ActionCatalog
    ├── ScorerProtocol  (impl: LexicalScorer)
    └── PolicyFilter
    └── returns SearchResult
                ├── matches: list[ScoredMatch]
                └── followups: list[str]

DescribeService
    ├── ActionCatalog
    └── PolicyFilter
    └── returns ActionEntry | StructuredError

ExecuteService
    ├── ActionCatalog
    ├── PolicyFilter
    ├── SchemaValidator
    ├── SpectrumHttpClient
    └── Summariser
    └── returns ExecuteResult | StructuredError
```

---

## Entities

### ActionEntry

File: `connector/models/action_entry.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `action_id` | `str` | ✅ | Unique key across catalog; fail-fast on duplicate at load |
| `domain` | `str` | ✅ | e.g. `"addressing"`, `"geocoding"` |
| `title` | `str` | ✅ | Human-readable short name |
| `description` | `str` | ✅ | 1–3 sentence description used for scoring |
| `keywords` | `list[str]` | ✅ | Bag of search tokens; ≥ 1 required |
| `inputs_schema` | `dict` | ✅ | JSON Schema Draft-07 object |
| `examples` | `list[ActionExample]` | ✅ | ≥ 1 required; each has `input` and `output` |
| `mapping` | `ActionMapping` | ✅ | How to call the backend |
| `notes` | `str \| None` | ❌ | Optional free-text for `describe` consumers (resolution: finding I3) |

**Validation rules**:
- `action_id` MUST be non-empty and unique in the catalog.
- `keywords` MUST have at least one element.
- `examples` MUST have at least one element.
- `inputs_schema` MUST be a non-empty dict.
- `mapping.operation` MUST be one of `"rest"`, `"graphql"`, `"mock"`.

---

### ActionExample

File: `connector/models/action_entry.py` (nested dataclass)

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `input` | `dict` | ✅ | Example arguments |
| `output` | `dict \| str` | ✅ | Example response |

---

### ActionMapping

File: `connector/models/action_entry.py` (nested dataclass)

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `operation` | `Literal["rest", "graphql", "mock"]` | ✅ | Routing strategy |
| `method` | `str \| None` | Conditional | Required for `rest`; e.g. `"POST"` |
| `path` | `str \| None` | Conditional | Required for `rest`; e.g. `"/v1/address/validate"` |
| `op_name` | `str \| None` | Conditional | Required for `graphql`; the operation name |

**Validation rule**: `method` + `path` required when `operation == "rest"`;
`op_name` required when `operation == "graphql"`; neither required for `"mock"`.

---

### ActionCatalog

File: `connector/models/catalog.py`

| Field | Type | Notes |
|-------|------|-------|
| `_entries` | `dict[str, ActionEntry]` | Internal; keyed by `action_id` |

**Methods**:

| Method | Signature | Notes |
|--------|-----------|-------|
| `get` | `(action_id: str) -> ActionEntry \| None` | `None` if not found |
| `all` | `() -> list[ActionEntry]` | All entries in load order |
| `size` | `() -> int` | Count of entries |

Construction: via `catalog_loader.load_catalog(path)` only.

---

### ScoredMatch

File: `connector/models/scored_match.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `action_id` | `str` | ✅ | |
| `title` | `str` | ✅ | |
| `domain` | `str` | ✅ | |
| `confidence` | `float` | ✅ | 0.0–1.0, clamped |
| `description_snippet` | `str` | ✅ | First 120 chars of description |

---

### SearchResult

File: `connector/models/search_result.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `matches` | `list[ScoredMatch]` | ✅ | Sorted descending by confidence; len 0–8 |
| `followups` | `list[str]` | ✅ | Non-empty when `max(confidence) < 0.7` or `matches` is empty (resolution: A2) |

---

### PolicyContext

File: `connector/models/policy_context.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `allowed_packs` | `list[str]` | ✅ | Pack names tenant is entitled to |
| `allowlist` | `list[str]` | ✅ | Explicit `action_id` overrides (allow) |
| `denylist` | `list[str]` | ✅ | Explicit `action_id` overrides (deny) |

**Precedence rule** (resolution: finding U1): If `action_id` appears in both `allowlist`
and `denylist`, **denylist takes precedence** — the action is denied.

**Policy evaluation order**:
```python
def is_entitled(action: ActionEntry, ctx: PolicyContext) -> bool:
    if action.action_id in ctx.denylist:     return False  # denylist wins
    if action.action_id in ctx.allowlist:    return True   # allowlist overrides pack
    return action.domain in ctx.allowed_packs              # default: pack check
```

POC stub: hardcoded at server startup; interface supports injection post-POC.

---

### StructuredError

File: `connector/models/errors.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `code` | `ErrorCode` | ✅ | See enum below |
| `message` | `str` | ✅ | Human-readable description |
| `details` | `dict \| None` | ❌ | Structured detail payload |

**ErrorCode enum** (stable — changes require a constitution amendment):

| Code | Meaning | Used by |
|------|---------|---------|
| `NOT_FOUND` | `action_id` does not exist in catalog | describe, execute |
| `FORBIDDEN` | Tenant not entitled to action | describe, execute (search silently omits) |
| `VALIDATION_ERROR` | Input args fail schema validation or tool inputs invalid | all three tools |
| `UPSTREAM_ERROR` | Spectrum API call failed or unrecognised `mapping.operation` | execute |

**`to_dict()` output shape**:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Unknown fields in arguments",
    "details": { "unknown_fields": ["foo", "bar"] }
  }
}
```

---

### ExecuteResult

File: `connector/models/execute_result.py`

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `action_id` | `str` | ✅ | |
| `result` | `dict \| str` | ✅ | Summarised if `truncated == True` |
| `truncated` | `bool` | ✅ | `True` when `json.dumps(payload)` exceeds 4 096 bytes (resolution: A1) |
| `metadata` | `ExecuteMetadata` | ✅ | Timing info (resolution: U4) |

### ExecuteMetadata

File: `connector/models/execute_result.py` (nested dataclass)

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `duration_ms` | `int` | ✅ | Wall-clock ms from execute call to return |

---

### ValidationResult

File: `connector/services/schema_validator.py`

| Field | Type | Notes |
|-------|------|-------|
| `valid` | `bool` | |
| `unknown_fields` | `list[str]` | Fields present in args but absent from schema `properties` |
| `missing_fields` | `list[str]` | Fields in schema `required` but absent from args |
| `other_errors` | `list[str]` | Type mismatches and other jsonschema messages |

---

## Service Contracts (interfaces)

### ScorerProtocol

File: `connector/services/scorer.py`

```python
class ScorerProtocol(Protocol):
    def score(self, goal: str, action: ActionEntry, domain_hint: str = "") -> float:
        """Returns confidence in [0.0, 1.0]."""
        ...
```

Scoring formula for `LexicalScorer`:
```
confidence = (keyword_overlap * 0.5 + title_overlap * 0.3 + desc_overlap * 0.2)
             * (1.5 if action.domain == domain_hint else 1.0)
```
Clamped to [0.0, 1.0]. Future `VectorScorer` need only implement this Protocol.

### PolicyFilter

File: `connector/models/policy_context.py`

```python
class PolicyFilter:
    def is_entitled(self, action: ActionEntry, ctx: PolicyContext) -> bool: ...
```

### SchemaValidator

File: `connector/services/schema_validator.py`

```python
class SchemaValidator:
    def validate(self, arguments: dict, inputs_schema: dict) -> ValidationResult: ...
```

Injects `"additionalProperties": false` into schema before validating to catch unknown fields.

### Summariser

File: `connector/services/summariser.py`

```python
def summarise(payload: dict, threshold_bytes: int = 4096) -> tuple[dict, bool]:
    """Returns (summary_or_original, was_truncated)."""
    ...
```

---

## Catalog Seed Schema

Each object in `connector/catalog/actions.seed.json` MUST match this shape:

```json
{
  "action_id": "addr.validate",
  "domain": "addressing",
  "title": "Validate Address",
  "description": "Validates and standardises a US postal address.",
  "keywords": ["validate", "address", "postal", "standardise", "us"],
  "inputs_schema": {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["address"],
    "properties": {
      "address": { "type": "string", "description": "Raw address string" }
    },
    "additionalProperties": false
  },
  "examples": [
    {
      "input":  { "address": "1 Global View, Troy, NY 12180" },
      "output": { "standardised": "1 GLOBAL VW, TROY NY 12180-8371" }
    }
  ],
  "mapping": {
    "operation": "mock",
    "method": null,
    "path": null,
    "op_name": null
  },
  "notes": "Returns USPS-standardised form. ZIP+4 appended when available."
}
```

Seed file MUST contain ≥ 10 entries across ≥ 2 domains. At least 3 entries MUST use
`"operation": "mock"` for POC execute testing.

