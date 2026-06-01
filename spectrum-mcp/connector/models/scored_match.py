"""ScoredMatch — result of a search scoring pass."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ScoredMatch:
    """A single scored match from a catalog search."""

    action_id: str
    title: str
    domain: str
    confidence: float  # 0.0–1.0
    description_snippet: str

