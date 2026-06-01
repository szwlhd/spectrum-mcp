"""Spectrum MCP Server - FastMCP instance with exactly 3 tools.

Constitution Principle I: Exactly 3 tools registered. No more.
Constitution Principle III: All logging to stderr via get_logger.
"""

from __future__ import annotations

import asyncio
import atexit
import os
import signal
import sys

from mcp.server.fastmcp import FastMCP

# Load .env from project root (no-op if file absent or dotenv not installed)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
except ImportError:
    pass

from connector.http_server import run_http
from connector.logging_config import get_logger
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.catalog_loader import load_catalog
from connector.services.describe_service import DescribeService
from connector.services.execute_service import ExecuteService
from connector.services.http_client import SpectrumHttpClient
from connector.services.schema_validator import SchemaValidator
from connector.services.scorer import LexicalScorer
from connector.services.search_service import SearchService
from connector.services.session_manager import SpectrumSessionManager
from connector.services.summariser import Summariser
from connector.tools.describe_tool import register_describe_tool
from connector.tools.execute_tool import register_execute_tool
from connector.tools.search_tool import register_search_tool

logger = get_logger(__name__)

# --- Server bootstrap ---

mcp_server = FastMCP("spectrum-mcp")

# Load catalog
_catalog_path = os.environ.get(
    "SPECTRUM_CATALOG_PATH",
    os.path.join(os.path.dirname(__file__), "catalog", "actions.seed.json"),
)

try:
    catalog = load_catalog(_catalog_path)
except SystemExit:
    raise
except Exception as exc:
    logger.error("Failed to load catalog: %s", exc)
    sys.exit(1)

# POC stub policy - all packs entitled
_default_policy_ctx = PolicyContext(
    allowed_packs=list({e.domain for e in catalog.all()}),
    allowlist=[],
    denylist=[],
)

# --- Session manager (Bearer token auth) ---
_base_url = os.environ.get("SPECTRUM_BASE_URL", "http://localhost:18080")
_username = os.environ.get("SPECTRUM_USERNAME")
_password = os.environ.get("SPECTRUM_PASSWORD")
_token_ttl = int(os.environ.get("SPECTRUM_TOKEN_TTL", "60"))

_session_manager: SpectrumSessionManager | None = None
if _username and _password:
    _session_manager = SpectrumSessionManager(
        base_url=_base_url,
        username=_username,
        password=_password,
        token_ttl_minutes=_token_ttl,
    )
    logger.info("Spectrum session manager initialised (Bearer token auth, TTL=%dmin)", _token_ttl)
else:
    logger.warning("SPECTRUM_USERNAME/PASSWORD not set — running without authentication")


def _shutdown_session() -> None:
    """Best-effort token invalidation on process exit."""
    if _session_manager is None:
        return
    try:
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(_session_manager.invalidate())
            return
        except RuntimeError:
            pass  # No running loop — run synchronously below
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(_session_manager.invalidate())
        finally:
            loop.close()
    except Exception:  # noqa: BLE001
        pass  # Best-effort only — suppress errors during process teardown


atexit.register(_shutdown_session)

def _handle_sigterm(signum: int, frame: object) -> None:
    _shutdown_session()
    sys.exit(0)

signal.signal(signal.SIGTERM, _handle_sigterm)

# --- Services ---
_policy_filter = PolicyFilter()
_scorer = LexicalScorer()
_search_service = SearchService(catalog=catalog, scorer=_scorer, policy=_policy_filter)
_describe_service = DescribeService(catalog=catalog, policy=_policy_filter)
_schema_validator = SchemaValidator()
_http_client = SpectrumHttpClient(
    base_url=_base_url,
    username=_username if not _session_manager else None,
    password=_password if not _session_manager else None,
    session_manager=_session_manager,
)
_summariser = Summariser()
_execute_service = ExecuteService(
    catalog=catalog,
    policy=_policy_filter,
    validator=_schema_validator,
    http_client=_http_client,
    summariser=_summariser,
)

# Register exactly 3 tools (Principle I)
register_search_tool(mcp_server, _search_service, _default_policy_ctx)
register_describe_tool(mcp_server, _describe_service, _default_policy_ctx)
register_execute_tool(mcp_server, _execute_service, _default_policy_ctx)


_VALID_TRANSPORTS = {"stdio", "http"}


def _validate_transport(value: str) -> str:
    """Return value if valid; exit(1) with a clear message if not."""
    if value not in _VALID_TRANSPORTS:
        logger.error(
            "Invalid MCP_TRANSPORT value '%s'. Accepted: %s",
            value,
            ", ".join(sorted(_VALID_TRANSPORTS)),
        )
        sys.exit(1)
    return value


def _parse_http_port(value: str) -> int:
    """Parse port string to int; exit(1) on non-integer."""
    try:
        port = int(value)
    except ValueError:
        logger.error("Invalid MCP_HTTP_PORT value '%s'. Must be an integer.", value)
        sys.exit(1)
    if not (1 <= port <= 65535):
        logger.error("Invalid MCP_HTTP_PORT value '%d'. Must be between 1 and 65535.", port)
        sys.exit(1)
    return port


def run() -> None:
    """Start the MCP server — transport selected via MCP_TRANSPORT env var.

    MCP_TRANSPORT=stdio (default): stdio JSON-RPC (original behaviour, unchanged).
    MCP_TRANSPORT=http: HTTP/SSE server via uvicorn on MCP_HTTP_HOST:MCP_HTTP_PORT.
    """
    transport = _validate_transport(os.environ.get("MCP_TRANSPORT", "stdio"))
    logger.info("Starting Spectrum MCP server (transport=%s)", transport)

    if transport == "stdio":
        mcp_server.run()
        return

    # HTTP mode
    host = os.environ.get("MCP_HTTP_HOST", "0.0.0.0")
    port = _parse_http_port(os.environ.get("MCP_HTTP_PORT", "8000"))
    api_key = os.environ.get("MCP_API_KEY") or None

    if api_key is None:
        logger.warning(
            "MCP_API_KEY is not set — HTTP endpoint is unauthenticated. "
            "Set MCP_API_KEY to require Bearer token auth on all inbound requests."
        )

    run_http(
        mcp_server=mcp_server,
        host=host,
        port=port,
        api_key=api_key,
        session_manager=_session_manager,
    )

