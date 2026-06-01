"""Scoring protocol and LexicalScorer implementation.

The ScorerProtocol defines a structural interface that any scorer must implement.
This allows swapping in a VectorScorer (or any other implementation) without
changing the SearchService or tool contract (FR-007).

Extension point: Any class implementing
    score(goal: str, action: ActionEntry, domain_hint: str = "") -> float
can be passed to SearchService as a drop-in replacement for LexicalScorer.
A future VectorScorer using sentence-transformers or similar embeddings would
implement this same Protocol.
"""

from __future__ import annotations

from typing import Protocol

from connector.models.action_entry import ActionEntry


class ScorerProtocol(Protocol):
    """Structural protocol for action scoring.

    Implementations must return a float in [0.0, 1.0] representing
    confidence that the action matches the goal.
    """

    def score(
        self, goal: str, action: ActionEntry, domain_hint: str = ""
    ) -> float: ...


class LexicalScorer:
    """Token-overlap scorer using keyword, title, and description matching.

    Scoring formula:
        confidence = (kw_overlap * 0.5 + title_overlap * 0.3 + desc_overlap * 0.2)
                     * domain_boost

    Where domain_boost = 1.5 if action.domain == domain_hint, else 1.0.
    Result is clamped to [0.0, 1.0].
    """

    def score(
        self, goal: str, action: ActionEntry, domain_hint: str = ""
    ) -> float:
        goal_tokens = set(goal.lower().split())
        if not goal_tokens:
            return 0.0

        kw_tokens = set(k.lower() for k in action.keywords)
        title_tokens = set(action.title.lower().split())
        desc_tokens = set(action.description.lower().split())

        kw_overlap = len(goal_tokens & kw_tokens) / max(len(goal_tokens), 1)
        title_overlap = len(goal_tokens & title_tokens) / max(len(title_tokens), 1)
        desc_overlap = len(goal_tokens & desc_tokens) / max(len(desc_tokens), 1)

        raw = kw_overlap * 0.5 + title_overlap * 0.3 + desc_overlap * 0.2

        domain_boost = 1.5 if (domain_hint and action.domain == domain_hint) else 1.0
        confidence = raw * domain_boost

        return max(0.0, min(1.0, confidence))

