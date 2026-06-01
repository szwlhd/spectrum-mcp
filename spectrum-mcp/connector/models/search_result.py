"""SearchResult dataclass."""

from __future__ import annotations

from dataclasses import dataclass, field

from connector.models.scored_match import ScoredMatch


@dataclass(frozen=True)
class SearchResult:
    """Result of a catalog search operation."""

    matches: list[ScoredMatch] = field(default_factory=list)
    followups: list[str] = field(default_factory=list)

