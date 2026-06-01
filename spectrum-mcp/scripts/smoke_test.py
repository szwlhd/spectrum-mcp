"""Smoke test: verify exactly 3 MCP tools are registered (SC-001).

Usage: python scripts/smoke_test.py
Exit 0 on pass, 1 on fail.
"""

from __future__ import annotations

import asyncio
import sys


async def check_tools() -> int:
    """Verify the server registers exactly 3 tools."""
    try:
        from connector.server import mcp_server

        tools = await mcp_server.list_tools()
        tool_names = sorted([t.name if hasattr(t, 'name') else str(t) for t in tools])

        expected = sorted([
            "spectrum_actions_search",
            "spectrum_actions_describe",
            "spectrum_actions_execute",
        ])

        if tool_names == expected:
            print(f"PASS: Exactly 3 tools registered: {tool_names}", file=sys.stderr)
            return 0
        else:
            print(f"FAIL: Expected {expected}, got {tool_names}", file=sys.stderr)
            return 1

    except Exception as exc:
        print(f"FAIL: Could not verify tools: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    return asyncio.run(check_tools())


if __name__ == "__main__":
    sys.exit(main())

