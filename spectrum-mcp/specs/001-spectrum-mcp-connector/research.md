# Research: Spectrum MCP Connector (Python POC)
**Feature**: `001-spectrum-mcp-connector`
**Date**: 2026-03-05
**Status**: Complete — all NEEDS CLARIFICATION resolved
---
## 1. MCP Python SDK — stdio Transport
**Decision**: Use `mcp` v1.26.0 with the `FastMCP` high-level API.
**Key pattern**:
```python
# pyproject.toml: mcp>=1.26.0
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("spectrum-mcp")
@mcp.tool()
async def spectrum_actions_search(goal: str, domain_hint: str = "", max_results: int = 6) -> dict:
    ...
if __name__ == "__main__":
    mcp.run()  # stdio by default
```
**Logging discipline** (Constitution Principle III):
```python
import logging, sys
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
# Never use print() in non-test code — stdout is owned by JSON-RPC
```
**Stdio gotchas**:
- stdout must not be reassigned — FastMCP.run() manages it internally.
- Signal handling: the SDK registers SIGINT/SIGTERM handlers; do not override.
- Tool names with dots (spectrum_actions_search) are valid in MCP spec.
**Alternatives considered**:
- Low-level `mcp.server.Server`: more boilerplate, no benefit for POC. Rejected.
- HTTP/SSE transport: explicitly out of scope (Constitution Principle III). Rejected.
---
## 2. JSON Schema Validation — `jsonschema` Draft-07
**Decision**: `jsonschema` v4.26.0 with `Draft7Validator`.
**Detecting unknown fields**:
```python
from jsonschema import Draft7Validator
def find_unknown_fields(arguments: dict, schema: dict) -> list[str]:
    allowed = set(schema.get("properties", {}).keys())
    return [k for k in arguments if k not in allowed]
```
**Detecting missing required fields**:
```python
def find_missing_fields(arguments: dict, schema: dict) -> list[str]:
    required = set(schema.get("required", []))
    return [f for f in required if f not in arguments]
```
**Alternatives considered**:
- `pydantic` v2: heavy dependency, requires runtime model generation. Rejected.
- `fastjsonschema`: less informative errors. Rejected.
---
## 3. HTTP Client — `httpx` Async
**Decision**: `httpx` v0.28.1 with `AsyncClient`, 10s timeout, no retry.
```python
import httpx
async def call_rest(method: str, url: str, payload: dict) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.request(method, url, json=payload)
        response.raise_for_status()
        return response.json()
```
**Error wrapping**:
```python
except httpx.HTTPStatusError as e:
    raise UpstreamError(f"Spectrum API returned {e.response.status_code}")
except httpx.RequestError as e:
    raise UpstreamError(f"Connection failed: {e}")
```
**Alternatives considered**: `aiohttp` (complex lifecycle), `requests` (blocks event loop). Both rejected.
---
## 4. Testing — `pytest` + `pytest-asyncio`
**Decision**: `pytest-asyncio` v1.3.0 with `asyncio_mode = "auto"`.
```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```
**Mock/spy pattern for policy-ordering test** (resolves analysis finding C2):
```python
async def test_execute_policy_checked_before_validation():
    mock_validator = AsyncMock()
    service = ExecuteService(catalog, policy=deny_all_policy, validator=mock_validator)
    result = await service.execute("addr.validate", {"address": "123 Main St"})
    assert result["error"]["code"] == "FORBIDDEN"
    mock_validator.validate.assert_not_called()  # MUST NOT be reached
```
---
## 5. Project Layout Decision
**Decision**: Single-project layout under `connector/` (aligns with Constitution Tech Stack).
```
connector/
├── __init__.py
├── __main__.py
├── server.py
├── logging_config.py
├── catalog/actions.seed.json
├── models/  (pure dataclasses)
├── services/ (business logic, no MCP imports)
└── tools/    (MCP adapter layer)
tests/
├── unit/       (no MCP server required)
└── integration/
```
---
## 6. Lexical Scorer Design
**Decision**: Token-overlap scoring with domain_hint multiplicative boost.
```
confidence = (keyword_overlap * 0.5 + title_overlap * 0.3 + desc_overlap * 0.2)
             * (1.5 if action.domain == domain_hint else 1.0)
```
Clamped to [0.0, 1.0]. `ScorerProtocol` keeps the door open for future vector scorer.
---
## 7. Resolved Analysis Findings
| Finding | Resolution |
|---------|-----------|
| I1 — tool name drift `precisely.*` | Corrected to `spectrum.*` throughout |
| I2/A3 — `max_results` ambiguity | **Silent clamp to [3, 8]** |
| I3 — `notes` missing from ActionEntry | Added as `notes: str \| None = None` |
| D1 — SC-001 ≤6 vs FR-003 exactly 3 | Plan targets **exactly 3** |
| A1 — summarisation threshold | **4 096 bytes** |
| A2 — followups threshold not in FR | Confidence **< 0.7** |
| C2 — policy ordering untested | Mock/spy pattern documented (section 4) |
| U1 — allowlist/denylist conflict | **Denylist takes precedence** |
| U2 — HTTP timeout/retry | 10s timeout, **no retry** |
| edge — unrecognised mapping.operation | Returns `UPSTREAM_ERROR` in http_client.py |
---
## 8. Dependency Pinning
```toml
[project]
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
```
