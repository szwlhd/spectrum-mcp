"""Unit tests for connector/http_server.py — HTTP transport mode.

Tests are written FIRST (TDD Red phase). They must FAIL until T006-T008 are implemented.
"""
from __future__ import annotations

import os
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.testclient import TestClient


# ---------------------------------------------------------------------------
# T004 — Transport dispatch / validation (server.py run() behaviour)
# ---------------------------------------------------------------------------

class TestTransportDispatch:
    """Tests for MCP_TRANSPORT validation and dispatch in server.run()."""

    def test_invalid_transport_exits(self, monkeypatch):
        """MCP_TRANSPORT=banana → SystemExit(1) with informative message."""
        monkeypatch.setenv("MCP_TRANSPORT", "banana")
        # Import fresh so module-level env reads pick up monkeypatched value
        import importlib
        import connector.server as srv
        with pytest.raises(SystemExit) as exc_info:
            # Call the validation helper directly once we have it; for now we
            # import and call run() which should validate transport on entry.
            importlib.reload(srv)
            srv._validate_transport("banana")
        assert exc_info.value.code == 1

    def test_invalid_port_exits(self, monkeypatch):
        """MCP_HTTP_PORT=abc → SystemExit(1)."""
        monkeypatch.setenv("MCP_TRANSPORT", "http")
        monkeypatch.setenv("MCP_HTTP_PORT", "abc")
        import importlib
        import connector.server as srv
        importlib.reload(srv)
        with pytest.raises((SystemExit, ValueError)):
            srv._parse_http_port("abc")

    def test_stdio_default_unchanged(self, monkeypatch):
        """Absent MCP_TRANSPORT → stdio path; mcp_server.run() called with no transport arg."""
        monkeypatch.delenv("MCP_TRANSPORT", raising=False)
        import importlib
        import connector.server as srv
        importlib.reload(srv)
        with patch.object(srv.mcp_server, "run") as mock_run:
            srv.run()
        mock_run.assert_called_once_with()

    def test_http_transport_calls_run_http(self, monkeypatch):
        """MCP_TRANSPORT=http → run_http() called (not mcp_server.run())."""
        monkeypatch.setenv("MCP_TRANSPORT", "http")
        monkeypatch.setenv("MCP_HTTP_HOST", "127.0.0.1")
        monkeypatch.setenv("MCP_HTTP_PORT", "9876")
        import importlib
        import connector.server as srv
        importlib.reload(srv)
        with patch("connector.server.run_http") as mock_run_http:
            srv.run()
        mock_run_http.assert_called_once()


# ---------------------------------------------------------------------------
# T013 — ApiKeyMiddleware unit tests  (US3 — write tests before T015/T016)
# ---------------------------------------------------------------------------

class TestApiKeyMiddleware:
    """Tests for ApiKeyMiddleware — written before implementation (RED phase)."""

    def _make_app(self, api_key: str | None = None):
        """Build a minimal app with ApiKeyMiddleware applied."""
        from connector.http_server import build_http_app
        mock_mcp = MagicMock()
        # sse_app() returns a tiny Starlette app we can compose
        from starlette.applications import Starlette
        from starlette.responses import PlainTextResponse
        from starlette.routing import Route

        async def echo(request):
            return PlainTextResponse("ok")

        mock_mcp.sse_app.return_value = Starlette(routes=[Route("/sse", echo)])
        return build_http_app(mock_mcp, api_key=api_key)

    def test_api_key_valid_passes(self):
        """Valid Bearer key → request processed (200)."""
        app = self._make_app(api_key="secret123")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse", headers={"Authorization": "Bearer secret123"})
        assert resp.status_code == 200

    def test_api_key_invalid_returns_401(self):
        """Wrong Bearer key → 401 JSON."""
        app = self._make_app(api_key="secret123")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse", headers={"Authorization": "Bearer wrong"})
        assert resp.status_code == 401
        assert resp.json() == {"error": "Unauthorized"}

    def test_api_key_missing_header_returns_401(self):
        """No Authorization header → 401 JSON."""
        app = self._make_app(api_key="secret123")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse")
        assert resp.status_code == 401

    def test_api_key_health_bypass(self):
        """GET /health bypasses key check even when key is configured."""
        app = self._make_app(api_key="secret123")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_no_api_key_no_auth_all_pass(self):
        """No key configured → all requests pass through without auth check."""
        app = self._make_app(api_key=None)
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/sse")
        assert resp.status_code == 200


# ---------------------------------------------------------------------------
# T017 — Health endpoint unit tests  (US4 — write before T019/T020)
# ---------------------------------------------------------------------------

class TestHealthEndpoint:
    """Tests for /health endpoint — written before implementation (RED phase)."""

    def _make_app(self, api_key: str | None = None):
        from connector.http_server import build_http_app
        from starlette.applications import Starlette
        from starlette.responses import PlainTextResponse
        from starlette.routing import Route

        mock_mcp = MagicMock()

        async def echo(request):
            return PlainTextResponse("ok")

        mock_mcp.sse_app.return_value = Starlette(routes=[Route("/sse", echo)])
        return build_http_app(mock_mcp, api_key=api_key)

    def test_health_returns_200(self):
        app = self._make_app()
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        assert resp.status_code == 200

    def test_health_returns_correct_json(self):
        app = self._make_app()
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        body = resp.json()
        assert body["status"] == "ok"
        assert body["transport"] == "sse"

    def test_health_always_200_even_when_key_configured(self):
        """Health endpoint bypasses API key middleware — no Authorization needed."""
        app = self._make_app(api_key="supersecret")
        client = TestClient(app, raise_server_exceptions=False)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

