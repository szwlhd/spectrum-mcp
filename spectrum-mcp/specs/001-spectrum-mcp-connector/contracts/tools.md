# MCP Tool Contracts: Spectrum MCP Connector

**Feature**: `001-spectrum-mcp-connector`
**Date**: 2026-03-05
**Transport**: stdio / JSON-RPC 2.0 (MCP protocol)
**Tool surface**: exactly 3 tools (Constitution Principle I — frozen)

All tools follow the MCP `tools/call` request/response shape. Error responses always use
the `StructuredError` envelope (`{error: {code, message, details}}`). No raw exceptions
or Python tracebacks are ever returned to the caller (SC-006).

---

## Tool: `spectrum_actions_search`

### Purpose

Discover Spectrum actions that can fulfil a natural-language goal. Returns ranked,
policy-filtered matches — never the full catalog.

### Input Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["goal"],
  "properties": {
    "goal": {
      "type": "string",
      "minLength": 1,
      "description": "Natural-language description of what the caller wants to accomplish."
    },
    "domain_hint": {
      "type": "string",
      "description": "Optional domain name to boost results (e.g. 'addressing', 'geocoding').",
      "default": ""
    },
    "max_results": {
      "type": "integer",
      "minimum": 3,
      "maximum": 8,
      "default": 6,
      "description": "Maximum results to return. Silently clamped to [3, 8] — no error raised."
    }
  },
  "additionalProperties": false
}
```

### Success Response

```json
{
  "matches": [
    {
      "action_id": "addr.validate",
      "title": "Validate Address",
      "domain": "addressing",
      "confidence": 0.87,
      "description_snippet": "Validates and standardises a US postal address."
    }
  ],
  "followups": []
}
```

**Guarantees**:
- `matches` length is between 0 and `max_results` (clamped to [3, 8]).
- Results are sorted descending by `confidence`.
- Unentitled actions are silently omitted (never surfaced, never counted).
- `followups` is non-empty when the highest `confidence` is below 0.7 **or** when
  `matches` is empty.

### Error Responses

| Condition | `code` | `details` |
|-----------|--------|-----------|
| `goal` is empty / whitespace-only | `VALIDATION_ERROR` | `{"field": "goal", "reason": "must be non-empty string"}` |
| `goal` field missing entirely | `VALIDATION_ERROR` | `{"missing_fields": ["goal"]}` |

---

## Tool: `spectrum_actions_describe`

### Purpose

Return the full input schema, examples, and notes for a specific action, enabling callers
to construct a valid `execute` call without out-of-band documentation.

### Input Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["action_id"],
  "properties": {
    "action_id": {
      "type": "string",
      "minLength": 1,
      "description": "The action identifier from a previous search result."
    }
  },
  "additionalProperties": false
}
```

### Success Response

```json
{
  "action_id": "addr.validate",
  "title": "Validate Address",
  "domain": "addressing",
  "description": "Validates and standardises a US postal address.",
  "inputs_schema": {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["address"],
    "properties": {
      "address": { "type": "string" }
    },
    "additionalProperties": false
  },
  "examples": [
    {
      "input":  { "address": "1 Global View, Troy, NY 12180" },
      "output": { "standardised": "1 GLOBAL VW, TROY NY 12180-8371" }
    }
  ],
  "notes": "Returns USPS-standardised form. ZIP+4 appended when available."
}
```

`notes` is `null` when not set on the catalog entry.

### Error Responses

| Condition | `code` | `details` |
|-----------|--------|-----------|
| `action_id` not in catalog | `NOT_FOUND` | `{"action_id": "<value>"}` |
| Tenant not entitled to action | `FORBIDDEN` | `{"action_id": "<value>"}` |
| `action_id` field missing | `VALIDATION_ERROR` | `{"missing_fields": ["action_id"]}` |

---

## Tool: `spectrum_actions_execute`

### Purpose

Execute a Spectrum action by `action_id` with validated arguments. Enforces policy,
validates inputs, proxies to the Spectrum API (or mock), and returns a concise result.

### Input Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["action_id", "arguments"],
  "properties": {
    "action_id": {
      "type": "string",
      "minLength": 1,
      "description": "The action identifier to execute."
    },
    "arguments": {
      "type": "object",
      "description": "Arguments conforming to the action's inputs_schema."
    }
  },
  "additionalProperties": false
}
```

### Execution Order (non-negotiable — FR-010, analysis finding C2)

```
1. Policy check     → FORBIDDEN if not entitled (SchemaValidator MUST NOT be called)
2. Schema validate  → VALIDATION_ERROR if arguments invalid
3. HTTP / mock call → UPSTREAM_ERROR on connection failure or unknown operation
4. Summarise        → truncated=true if json.dumps(payload) > 4096 bytes
5. Return ExecuteResult
```

### Success Response

```json
{
  "action_id": "addr.validate",
  "result": {
    "standardised": "1 GLOBAL VW, TROY NY 12180-8371",
    "deliverable": true
  },
  "truncated": false,
  "metadata": {
    "duration_ms": 42
  }
}
```

When `truncated` is `true`, `result` contains a summary object:

```json
{
  "action_id": "geo.batch_geocode",
  "result": {
    "_summary": "Batch geocode returned 512 records. Showing first 3.",
    "records": ["...", "...", "..."]
  },
  "truncated": true,
  "metadata": { "duration_ms": 310 }
}
```

### Error Responses

| Condition | `code` | `details` |
|-----------|--------|-----------|
| Tenant not entitled | `FORBIDDEN` | `{"action_id": "<value>"}` |
| `action_id` not in catalog | `NOT_FOUND` | `{"action_id": "<value>"}` |
| Unknown fields in `arguments` | `VALIDATION_ERROR` | `{"unknown_fields": ["foo"]}` |
| Missing required fields in `arguments` | `VALIDATION_ERROR` | `{"missing_fields": ["address"]}` |
| Type mismatch in `arguments` | `VALIDATION_ERROR` | `{"errors": ["<jsonschema message>"]}` |
| Spectrum API unreachable | `UPSTREAM_ERROR` | `{"reason": "Connection failed: ..."}` |
| Spectrum API 4xx/5xx | `UPSTREAM_ERROR` | `{"status_code": 422, "reason": "..."}` |
| Unrecognised `mapping.operation` | `UPSTREAM_ERROR` | `{"operation": "<value>"}` |

---

## Shared Error Envelope

All error responses from all three tools wrap errors in a top-level `error` key:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Unknown fields in arguments: foo, bar",
    "details": {
      "unknown_fields": ["foo", "bar"]
    }
  }
}
```

- `details` is `null` when no structured detail is applicable.
- `code` values are stable — renaming any code requires a constitution amendment.
- No Python traceback or raw exception string will ever appear in a response (SC-006).

