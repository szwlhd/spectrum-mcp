"""PolicyContext and PolicyFilter — entitlement checking.

POC stub: PolicyContext is hardcoded at server startup. The PolicyFilter
interface supports injection of a real provider post-POC.

Precedence rule: denylist > allowlist > pack entitlement.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from connector.models.action_entry import ActionEntry


@dataclass(frozen=True)
class PolicyContext:
    """Stub tenant entitlement context."""

    allowed_packs: list[str] = field(default_factory=list)
    allowlist: list[str] = field(default_factory=list)
    denylist: list[str] = field(default_factory=list)


class PolicyFilter:
    """Checks whether a tenant is entitled to a specific action.

    Precedence: denylist beats allowlist beats pack check.
    """

    def is_entitled(self, action: ActionEntry, ctx: PolicyContext) -> bool:
        """Return True if the tenant may access this action."""
        if action.action_id in ctx.denylist:
            return False
        if action.action_id in ctx.allowlist:
            return True
        return action.domain in ctx.allowed_packs

