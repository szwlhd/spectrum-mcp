"""StructuredError and ErrorCode — canonical error envelope."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    """Stable error codes — changes require a constitution amendment."""

    NOT_FOUND = "NOT_FOUND"
    FORBIDDEN = "FORBIDDEN"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UPSTREAM_ERROR = "UPSTREAM_ERROR"
    AUTH_ERROR = "AUTH_ERROR"


@dataclass(frozen=True)
class StructuredError:
    """Canonical error envelope returned by all three tools."""

    code: ErrorCode
    message: str
    details: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the standard error envelope shape."""
        return {
            "error": {
                "code": self.code.value,
                "message": self.message,
                "details": self.details,
            }
        }


class UpstreamError(Exception):
    """Exception wrapper around StructuredError for use in try/except.

    Used by http_client to raise catchable errors that carry a StructuredError.
    """

    def __init__(self, structured: StructuredError) -> None:
        super().__init__(structured.message)
        self.structured = structured


