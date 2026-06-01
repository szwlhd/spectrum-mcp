"""ExecuteResult and ExecuteMetadata dataclasses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ExecuteMetadata:
    """Timing metadata for an action execution."""

    duration_ms: int


@dataclass(frozen=True)
class ExecuteResult:
    """Wrapper around a Spectrum API response."""

    action_id: str
    result: dict[str, Any] | str
    truncated: bool
    metadata: ExecuteMetadata

