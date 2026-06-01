"""MCP tool: spectrum_actions_search

Registers the search tool with FastMCP. Delegates to SearchService.
Constitution Principle I: confirms 3-tool surface.
Constitution Principle III: zero print() to stdout.
"""

from __future__ import annotations

from typing import Any

from connector.logging_config import get_logger
from connector.models.errors import ErrorCode, StructuredError

logger = get_logger(__name__)


def register_search_tool(mcp: Any, search_service: Any, default_policy_ctx: Any) -> None:
    """Register spectrum_actions_search on the given FastMCP instance."""

    @mcp.tool(name="spectrum_actions_search")
    async def spectrum_actions_search(
        goal: str = "",
        domain_hint: str = "",
        max_results: int = 6,
    ) -> dict:
        """Search the Spectrum Action Catalog for actions matching a natural-language goal.

        Args:
            goal: Natural-language description of what you want to accomplish.
            domain_hint: Optional domain name to boost results (e.g. 'addressing').
            max_results: Max results to return (silently clamped to 3-8, default 6).
        """
        try:
            if not goal or not goal.strip():
                return StructuredError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message="goal must be a non-empty string",
                    details={"field": "goal", "reason": "must be non-empty"},
                ).to_dict()

            result = search_service.search(goal, domain_hint, max_results, default_policy_ctx)

            if isinstance(result, StructuredError):
                return result.to_dict()

            return {
                "matches": [
                    {
                        "action_id": m.action_id,
                        "title": m.title,
                        "domain": m.domain,
                        "confidence": m.confidence,
                        "description_snippet": m.description_snippet,
                    }
                    for m in result.matches
                ],
                "followups": result.followups,
            }
        except Exception as exc:
            logger.error("Unexpected error in search: %s", exc, exc_info=True)
            return StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message="Internal server error",
                details=None,
            ).to_dict()

