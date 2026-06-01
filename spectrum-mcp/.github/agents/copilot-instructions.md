# Spectrum MCP Development Guidelines

Auto-generated from feature plans `001-spectrum-mcp-connector`, `004-http-transport-docker`. Last updated: 2026-03-24

## Active Technologies

| Concern | Choice |
|---------|--------|
| Language | Python 3.13 (`requires-python = ">=3.11"`) |
| MCP transport | `mcp>=1.26.0` — `FastMCP`; stdio (default) **or** HTTP/SSE (`MCP_TRANSPORT=http`) |
| HTTP server (transport) | `uvicorn[standard]>=0.42.0` — ASGI server for HTTP mode |
| ASGI framework | `starlette>=0.52.1` — returned by `FastMCP.sse_app()`; used for middleware + health route |
| Input validation | `jsonschema>=4.23.0` — Draft-07 |
| HTTP client | `httpx>=0.28.0` — async, used for calls to Spectrum backend |
| Testing | `pytest>=8.0` + `pytest-asyncio>=1.3.0` (`asyncio_mode = "auto"`) + Starlette `TestClient` |
| Persistence | None — file-based catalog only |
| Container | `python:3.13-slim` Docker image; non-root user `spectrum` |

## Project Structure

```text
connector/
├── __init__.py
├── __main__.py           # python -m connector
├── server.py             # FastMCP instance + 3-tool registration
├── logging_config.py     # stderr-only logging
├── catalog/
│   └── actions.seed.json
├── models/               # Pure dataclasses — no I/O
│   ├── action_entry.py   # ActionEntry, ActionExample, ActionMapping
│   ├── catalog.py        # ActionCatalog
│   ├── scored_match.py
│   ├── search_result.py
│   ├── execute_result.py # ExecuteResult, ExecuteMetadata
│   ├── policy_context.py # PolicyContext, PolicyFilter
│   └── errors.py         # StructuredError, ErrorCode
├── http_server.py        # NEW (004): Starlette app builder, ApiKeyMiddleware, /health
├── services/             # Business logic — no MCP imports
│   ├── catalog_loader.py
│   ├── scorer.py         # ScorerProtocol + LexicalScorer
│   ├── search_service.py
│   ├── describe_service.py
│   ├── schema_validator.py
│   ├── execute_service.py
│   ├── http_client.py
│   └── summariser.py
└── tools/                # MCP adapter layer
    ├── search_tool.py
    ├── describe_tool.py
    └── execute_tool.py

tests/
├── unit/       # No MCP server required
└── integration/
```

## Commands

```bash
# Install (stdio mode)
pip install -e ".[dev]"

# Install with HTTP transport support
pip install -e ".[http,dev]"

# Run server (stdio — default)
python -m connector

# Run server (HTTP/SSE mode)
MCP_TRANSPORT=http MCP_HTTP_PORT=8000 MCP_API_KEY=secret python -m connector

# Run all tests
pytest tests/ -v --tb=short

# Run unit tests only
pytest tests/unit/ -v

# Run integration tests only
pytest tests/integration/ -v

# Docker build
docker build -t spectrum-mcp:latest .

# Docker run (HTTP mode)
docker run --rm --network host \
  -e MCP_TRANSPORT=http -e MCP_API_KEY=secret \
  -e SPECTRUM_BASE_URL=http://127.0.0.1:18080 \
  -e SPECTRUM_USERNAME=admin -e SPECTRUM_PASSWORD=admin \
  spectrum-mcp:latest
```

## Code Style

- **No `print()` in non-test code** — stdout belongs to JSON-RPC. Use `logging` to `stderr` only.
- All loggers created via `connector.logging_config.get_logger(name)`.
- All error responses use `StructuredError.to_dict()` — never raw exception strings.
- `ErrorCode` enum values are stable contract — do not rename without a constitution amendment.
- `asyncio_mode = "auto"` in `pyproject.toml` — no `@pytest.mark.asyncio` needed on test functions.

## Architecture Rules (from Constitution v1.0.0)

- **Exactly 3 MCP tools** — `spectrum_actions_search`, `.describe`, `.execute`. Never register a 4th.
- **Catalog-first** — every new action MUST have a complete entry in `actions.seed.json` before any implementation task.
- **Execution order in `ExecuteService`** — policy check → schema validate → HTTP call → summarise. `SchemaValidator` MUST NOT be called when policy is FORBIDDEN.
- **Summariser threshold** — 4 096 bytes (`json.dumps` length). Sets `truncated=True` in `ExecuteResult`.
- **Policy precedence** — denylist beats allowlist beats pack entitlement check.
- **`max_results` clamping** — silently clamped to [3, 8]; no error raised.
- **Followups threshold** — included when highest confidence < 0.7 or matches list is empty.
- **HTTP mode transport** — `MCP_TRANSPORT=http` uses `FastMCP.sse_app()` (Starlette) + uvicorn. SSE routes: `GET /sse`, `POST /messages`. Health: `GET /health`.
- **API key** — checked via `ApiKeyMiddleware` (Starlette `BaseHTTPMiddleware`). `/health` bypasses auth. Key never logged.
- **HTTP mode secrets** — `MCP_API_KEY`, `SPECTRUM_PASSWORD` are runtime env vars only. Never hardcoded, never baked into Docker image.
- **Graceful shutdown** — Starlette `lifespan` async context manager calls `_session_manager.invalidate()` on SIGTERM.

## Recent Changes

- `001-spectrum-mcp-connector` (2026-03-05): Initial POC — 3-tool gateway server, Action Catalog, lexical scorer, policy stub, mock HTTP execution.
- `004-http-transport-docker` (2026-03-24): HTTP/SSE transport mode (`MCP_TRANSPORT=http`), API key middleware, `/health` endpoint, `Dockerfile`, `docker-compose.yml` update, `[http]` pyproject extra.

<!-- MANUAL ADDITIONS START -->
<!-- MANUAL ADDITIONS END -->

