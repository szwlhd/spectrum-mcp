"""Integration tests for HTTP transport — T005, T014, T018.

Tests use Starlette TestClient against build_http_app().
Tests marked with @pytest.mark.live require a running Spectrum server.
"""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient


def _make_test_mcp_server():
    """Return a mock FastMCP whose sse_app() returns a minimal Starlette app."""
    mock_mcp = MagicMock()

    async def echo_sse(request):
        return PlainTextResponse("streaming...", media_type="text/event-stream")

    mock_mcp.sse_app.return_value = Starlette(routes=[Route("/sse", echo_sse)])
    return mock_mcp


# ---------------------------------------------------------------------------
# T005 — SSE endpoint accessible (US1)
# ---------------------------------------------------------------------------

class TestSseEndpoint:
    """GET /sse is reachable and returns SSE content-type."""

    def test_sse_endpoint_accessible(self):
        """build_http_app() → TestClient GET /sse → 200 text/event-stream."""
        from connector.http_server import build_http_app
        app = build_http_app(_make_test_mcp_server())
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse")
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")


# ---------------------------------------------------------------------------
# T014 — 401 / auth integration (US3)
# ---------------------------------------------------------------------------

class TestApiKeyIntegration:
    """Integration-level auth tests via TestClient."""

    def test_401_when_key_set_and_missing_header(self):
        """MCP_API_KEY configured → missing Authorization → 401."""
        from connector.http_server import build_http_app
        app = build_http_app(_make_test_mcp_server(), api_key="mykey")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse")
        assert resp.status_code == 401
        assert resp.json()["error"] == "Unauthorized"

    def test_accepts_valid_bearer_token(self):
        """Valid Authorization: Bearer mykey → request passes through."""
        from connector.http_server import build_http_app
        app = build_http_app(_make_test_mcp_server(), api_key="mykey")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse", headers={"Authorization": "Bearer mykey"})
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# T018 — Health endpoint integration (US4)
# ---------------------------------------------------------------------------

class TestHealthIntegration:
    """Integration-level health check tests via TestClient."""

    def test_health_response_format(self):
        """GET /health → 200, body has status=ok and transport=sse."""
        from connector.http_server import build_http_app
        app = build_http_app(_make_test_mcp_server())
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        assert resp.status_code == 200
        body = resp.json()
        assert body == {"status": "ok", "transport": "sse"}

    def test_health_accessible_without_auth_even_when_key_set(self):
        """/health always reachable — no Authorization needed."""
        from connector.http_server import build_http_app
        app = build_http_app(_make_test_mcp_server(), api_key="secret")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        assert resp.status_code == 200

