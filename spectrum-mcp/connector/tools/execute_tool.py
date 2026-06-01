"""MCP tool: spectrum_actions_execute

Registers the execute tool with FastMCP. Delegates to ExecuteService.
Constitution Principle I: confirms 3-tool surface.
Constitution Principle III: zero print() to stdout.
"""

from __future__ import annotations

from typing import Any, Optional

from connector.logging_config import get_logger
from connector.models.errors import ErrorCode, StructuredError
from connector.models.execute_result import ExecuteResult

logger = get_logger(__name__)


def register_execute_tool(
    mcp: Any,
    execute_service: Any = None,
    default_policy_ctx: Any = None,
) -> None:
    """Register spectrum_actions_execute on the given FastMCP instance."""

    @mcp.tool(name="spectrum_actions_execute")
    async def spectrum_actions_execute(
        action_id: str = "", arguments: Optional[dict] = None
    ) -> dict:
        """Execute a Spectrum action by action_id with validated arguments.

        Args:
            action_id: The action identifier to execute.
            arguments: Arguments conforming to the action's inputs_schema.
        """
        try:
            if not action_id or not action_id.strip():
                return StructuredError(
                    code=ErrorCode.VALIDATION_ERROR,
                    message="action_id must be a non-empty string",
                    details={"missing_fields": ["action_id"]},
                ).to_dict()

            if arguments is None:
                arguments = {}

            if execute_service is None:
                return {"status": "not_implemented"}

            result = await execute_service.execute(
                action_id, arguments, default_policy_ctx
            )

            if isinstance(result, StructuredError):
                return result.to_dict()

            # Serialize ExecuteResult
            return {
                "action_id": result.action_id,
                "result": result.result,
                "truncated": result.truncated,
                "metadata": {"duration_ms": result.metadata.duration_ms},
            }
        except Exception as exc:
            logger.error("Unexpected error in execute: %s", exc, exc_info=True)
            return StructuredError(
                code=ErrorCode.UPSTREAM_ERROR,
                message="Internal server error",
                details=None,
            ).to_dict()
