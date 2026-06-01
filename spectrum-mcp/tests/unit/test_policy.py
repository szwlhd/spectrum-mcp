"""Unit tests for PolicyContext and PolicyFilter."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.policy_context import PolicyContext, PolicyFilter


def _make_entry(action_id: str, domain: str = "addressing") -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=f"Action {action_id}",
        description=f"Desc for {action_id}",
        keywords=["test"],
        inputs_schema={"type": "object", "properties": {}},
        examples=[ActionExample(input={}, output={})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=None,
    )


class TestPolicyFilter:
    def setup_method(self):
        self.policy_filter = PolicyFilter()

    def test_action_in_allowed_packs(self):
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        action = _make_entry("addr.validate", domain="addressing")
        assert self.policy_filter.is_entitled(action, ctx) is True

    def test_action_domain_not_in_packs(self):
        ctx = PolicyContext(allowed_packs=["geocoding"], allowlist=[], denylist=[])
        action = _make_entry("addr.validate", domain="addressing")
        assert self.policy_filter.is_entitled(action, ctx) is False

    def test_allowlist_overrides_pack_absence(self):
        ctx = PolicyContext(
            allowed_packs=["geocoding"],
            allowlist=["addr.validate"],
            denylist=[],
        )
        action = _make_entry("addr.validate", domain="addressing")
        assert self.policy_filter.is_entitled(action, ctx) is True

    def test_denylist_beats_allowlist(self):
        ctx = PolicyContext(
            allowed_packs=["addressing"],
            allowlist=["addr.validate"],
            denylist=["addr.validate"],
        )
        action = _make_entry("addr.validate", domain="addressing")
        assert self.policy_filter.is_entitled(action, ctx) is False

    def test_denylist_beats_pack(self):
        ctx = PolicyContext(
            allowed_packs=["addressing"],
            allowlist=[],
            denylist=["addr.validate"],
        )
        action = _make_entry("addr.validate", domain="addressing")
        assert self.policy_filter.is_entitled(action, ctx) is False

