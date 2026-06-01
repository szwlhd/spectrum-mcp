"""HTTP transport layer for Spectrum MCP Connector.

Provides SSE-based HTTP transport (FastMCP sse_app) with:
  - Optional API key authentication (ApiKeyMiddleware)
  - /health liveness endpoint
  - Graceful shutdown via Starlette lifespan (session token invalidation)

Constitution Note: Principle III (Stdio Transport) is intentionally violated by this module.
Justification documented in specs/004-http-transport-docker/plan.md Complexity Tracking.
All diagnostic output goes to stderr only (Principle III logging sub-rule still enforced).
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any

import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from connector.logging_config import get_logger

if TYPE_CHECKING:
    from connector.services.session_manager import SpectrumSessionManager
    from mcp.server.fastmcp import FastMCP

logger = get_logger(__name__)


# ---------------------------------------------------------------------------
# Health endpoint (US4)
# ---------------------------------------------------------------------------

async def _health_endpoint(request: Request) -> JSONResponse:
    """Liveness probe. Returns {"status": "ok", "transport": "sse"} with HTTP 200."""
    return JSONResponse({"status": "ok", "transport": "sse"})


# ---------------------------------------------------------------------------
# API key middleware (US3)
# Pure ASGI implementation — does NOT inherit BaseHTTPMiddleware so it never
# buffers the response body.  This is required for SSE streaming to work.
# ---------------------------------------------------------------------------

class ApiKeyMiddleware:
    """Pure ASGI middleware that enforces Authorization: Bearer <key>.

    - Requests to /health bypass the check regardless of key configuration.
    - When api_key is None or empty, all requests are passed through.
    - Invalid or missing keys return 401 JSON before any tool logic executes.
    - The key value is never logged.
    - Uses the raw ASGI interface so SSE streaming is never buffered.
    """

    def __init__(self, app: Any, api_key: str | None = None) -> None:
        self.app = app
        self._api_key = api_key or None

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        # Pass lifespan and websocket scopes through unchanged
        if scope["type"] not in ("http",):
            await self.app(scope, receive, send)
            return

        # /health always bypasses auth
        if scope.get("path", "") == "/health":
            await self.app(scope, receive, send)
            return

        # No key configured → pass all requests through
        if not self._api_key:
            await self.app(scope, receive, send)
            return

        # Validate Authorization: Bearer <key>
        headers = {k.lower(): v for k, v in scope.get("headers", [])}
        auth = headers.get(b"authorization", b"").decode()
        if auth == f"Bearer {self._api_key}":
            await self.app(scope, receive, send)
            return

        # Reject — return 401 before any tool logic runs
        response = JSONResponse({"error": "Unauthorized"}, status_code=401)
        await response(scope, receive, send)


# ---------------------------------------------------------------------------
# App factory (US1 + US3 + US4)
# ---------------------------------------------------------------------------

def build_http_app(
    mcp_server: "FastMCP",
    api_key: str | None = None,
    session_manager: "SpectrumSessionManager | None" = None,
    lifespan: Any = None,
) -> Any:
    """Build and return an ASGI app for HTTP/SSE transport.

    Composes (in order):
      - GET /health  — liveness probe (bypasses API key check)
      - Mount /      — FastMCP SSE app (GET /sse, POST /messages)
    With optional ApiKeyMiddleware wrapping (pure ASGI, SSE-safe).
    """
    routes = [
        Route("/health", _health_endpoint, methods=["GET"]),
        Mount("/", app=mcp_server.sse_app()),
    ]

    starlette_app = Starlette(routes=routes, lifespan=lifespan)

    if api_key:
        return ApiKeyMiddleware(starlette_app, api_key=api_key)
    return starlette_app


# ---------------------------------------------------------------------------
# HTTP runner (US1)
# ---------------------------------------------------------------------------

def run_http(
    mcp_server: "FastMCP",
    host: str,
    port: int,
    api_key: str | None = None,
    session_manager: "SpectrumSessionManager | None" = None,
) -> None:
    """Start the HTTP server with uvicorn.

    Builds the Starlette app via build_http_app(), wraps it with a lifespan
    context manager for graceful session cleanup on SIGTERM, then runs
    uvicorn on the given host/port. Blocks until the server exits.
    """

    @asynccontextmanager
    async def lifespan(app: Any):  # noqa: ANN001
        logger.info("Spectrum MCP HTTP server starting on %s:%d", host, port)
        yield
        # Shutdown phase — invalidate Spectrum session token
        if session_manager is not None:
            logger.info("HTTP server shutting down — invalidating Spectrum session token")
            try:
                await session_manager.invalidate()
            except Exception as exc:  # noqa: BLE001
                logger.warning("Session invalidation on HTTP shutdown failed: %s", exc)

    app = build_http_app(
        mcp_server,
        api_key=api_key,
        session_manager=session_manager,
        lifespan=lifespan,
    )

    uvicorn.run(
        app,
        host=host,
        port=port,
        log_config=None,   # use our own stderr logging, not uvicorn's default
        access_log=False,
    )
