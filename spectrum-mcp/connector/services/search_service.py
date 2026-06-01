"""SearchService — orchestrates search scoring, policy filtering, and ranking."""

from __future__ import annotations

from connector.logging_config import get_logger
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.models.scored_match import ScoredMatch
from connector.models.search_result import SearchResult
from connector.services.scorer import ScorerProtocol

logger = get_logger(__name__)

_MIN_RESULTS = 3
_MAX_RESULTS = 8
_FOLLOWUP_THRESHOLD = 0.7


class SearchService:
    """Searches the catalog using a scorer, policy filter, and ranking."""

    def __init__(
        self,
        catalog: ActionCatalog,
        scorer: ScorerProtocol,
        policy: PolicyFilter,
    ) -> None:
        self._catalog = catalog
        self._scorer = scorer
        self._policy = policy

    def search(
        self,
        goal: str,
        domain_hint: str,
        max_results: int,
        ctx: PolicyContext,
    ) -> SearchResult | StructuredError:
        """Search the catalog for actions matching the goal.

        Returns SearchResult on success or StructuredError on validation failure.
        """
        # Validate goal
        if not goal or not goal.strip():
            return StructuredError(
                code=ErrorCode.VALIDATION_ERROR,
                message="goal must be a non-empty string",
                details={"field": "goal", "reason": "must be non-empty"},
            )

        # Clamp max_results silently to [3, 8]
        max_results = max(_MIN_RESULTS, min(_MAX_RESULTS, max_results))

        # Score all catalog entries
        scored: list[tuple[float, ScoredMatch]] = []
        for action in self._catalog.all():
            # Policy filter: silently omit unentitled actions
            if not self._policy.is_entitled(action, ctx):
                continue

            confidence = self._scorer.score(goal, action, domain_hint)
            if confidence > 0.0:
                match = ScoredMatch(
                    action_id=action.action_id,
                    title=action.title,
                    domain=action.domain,
                    confidence=round(confidence, 4),
                    description_snippet=action.description[:120],
                )
                scored.append((confidence, match))

        # Sort descending by confidence
        scored.sort(key=lambda x: x[0], reverse=True)

        # Cap results
        matches = [m for _, m in scored[:max_results]]

        # Generate followups
        followups: list[str] = []
        if not matches:
            followups.append(
                "No matching actions found. Try rephrasing your goal or "
                "check available domains with a broader search."
            )
        elif matches[0].confidence < _FOLLOWUP_THRESHOLD:
            followups.append(
                f"Top match confidence is {matches[0].confidence:.2f}. "
                "Consider adding a domain_hint or refining your goal."
            )

        return SearchResult(matches=matches, followups=followups)

