"""Logging configuration for Spectrum MCP Connector.
All logging goes to stderr only - stdout is reserved for JSON-RPC frames.
Constitution Principle III: No diagnostic output may go to stdout.
"""
import logging
import sys
def _configure_logging() -> None:
    """Configure root logger to write exclusively to stderr."""
    root = logging.getLogger()
    # Remove any existing handlers that might target stdout
    for handler in root.handlers[:]:
        if (
            isinstance(handler, logging.StreamHandler)
            and handler.stream is sys.stdout
        ):
            root.removeHandler(handler)
    # Ensure we have a stderr handler
    if not any(
        isinstance(h, logging.StreamHandler) and h.stream is sys.stderr
        for h in root.handlers
    ):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s [%(name)s] %(levelname)s: %(message)s",
                datefmt="%Y-%m-%dT%H:%M:%S",
            )
        )
        root.addHandler(handler)
    root.setLevel(logging.INFO)
# Configure on import
_configure_logging()
def get_logger(name: str) -> logging.Logger:
    """Return a named logger that writes to stderr only.
    Args:
        name: Logger name, typically __name__ of the calling module.
    Returns:
        A logging.Logger instance configured for stderr output.
    """
    return logging.getLogger(name)
