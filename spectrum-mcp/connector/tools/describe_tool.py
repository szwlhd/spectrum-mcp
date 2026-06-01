"""MCP tool: spectrum_actions_describe

Registers the describe tool with FastMCP. Delegates to DescribeService.
Constitution Principle I: confirms 3-tool surface.
Constitution Principle III: zero print() to stdout.
"""

from __future__ import annotations

from typing import Any

from connector.logging_config import get_logger
from connector.models.action_entry import ActionEntry
from connector.models.errors import ErrorCode, StructuredError

logger = get_logger(__name__)


def register_describe_tool(mcp: Any, describe_service: Any = None, default_policy_ctx: Any = None) -> None:
    """Register spectrum_actions_describe on the given FastMCP instance."""

    @mcp.tool(name="spectrum_actions_describe")
    async def spectrum_actions_describe(action_id: str = "") -> dict:
        """Describe a Spectrum action by its action_id. Returns schema, examples, and notes."""
        try:
            if not action_id or not action_id.strip():
                return StructuredError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message="action_id must be a non-empty string",
                    details={"missing_fields": ["action_id"]},
                ).to_dict()

            if describe_service is None:
                return {"status": "not_implemented"}

            result = describe_service.describe(action_id, default_policy_ctx)

            if isinstance(result, StructuredError):
                return result.to_dict()

            # Serialize ActionEntry to response dict
            return {
                "action_id": result.action_id,
                "title": result.title,
                "domain": result.domain,
                "description": result.description,
                "inputs_schema": result.inputs_schema,
                "examples": [
                    {"input": ex.input, "output": ex.output}
                    for ex in result.examples
                ],
                "notes": result.notes,
            }
        except Exception as exc:
            logger.error("Unexpected error in describe: %s", exc, exc_info=True)
            return StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message="Internal server error",
                details=None,
            ).to_dict()
