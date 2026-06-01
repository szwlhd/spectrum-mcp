"""Entry point for python -m connector."""

from __future__ import annotations

import sys

from connector.logging_config import get_logger

logger = get_logger(__name__)


def main() -> None:
    """Start the Spectrum MCP server."""
    try:
        from connector.server import run
        run()
    except SystemExit:
        raise
    except Exception as exc:
        logger.error("Fatal startup error: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

