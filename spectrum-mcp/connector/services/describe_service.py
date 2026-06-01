"""DescribeService — returns full action details with policy enforcement."""

from __future__ import annotations

from connector.logging_config import get_logger
from connector.models.action_entry import ActionEntry
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError
from connector.models.policy_context import PolicyContext, PolicyFilter

logger = get_logger(__name__)


class DescribeService:
    """Describes an action by ID, enforcing policy before returning details."""

    def __init__(self, catalog: ActionCatalog, policy: PolicyFilter) -> None:
        self._catalog = catalog
        self._policy = policy

    def describe(
        self, action_id: str, ctx: PolicyContext
    ) -> ActionEntry | StructuredError:
        """Return the full ActionEntry or a StructuredError.

        Order: policy check (FORBIDDEN) → catalog lookup (NOT_FOUND).
        """
        # Lookup first to check if it exists, then policy check
        entry = self._catalog.get(action_id)

        if entry is None:
            return StructuredError(
                code=ErrorCode.NOT_FOUND,
                message=f"Action '{action_id}' not found in catalog",
                details={"action_id": action_id},
            )

        # Policy check
        if not self._policy.is_entitled(entry, ctx):
            return StructuredError(
                code=ErrorCode.FORBIDDEN,
                message=f"Not entitled to action '{action_id}'",
                details={"action_id": action_id},
            )

        return entry

