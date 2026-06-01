"""Integration tests for spectrum_actions_describe tool."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.describe_service import DescribeService


def _make_entry(action_id: str, domain: str = "addressing", notes: str = "Test notes") -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=f"Action {action_id}",
        description=f"Description for {action_id}.",
        keywords=["test"],
        inputs_schema={"type": "object", "required": ["address"], "properties": {"address": {"type": "string"}}},
        examples=[ActionExample(input={"address": "123 Main"}, output={"valid": True})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=notes,
    )


def _build_service() -> tuple[DescribeService, ActionCatalog]:
    catalog = ActionCatalog([
        _make_entry("addr.validate", "addressing"),
        _make_entry("geo.reverse", "geocoding"),
    ])
    return DescribeService(catalog=catalog, policy=PolicyFilter()), catalog


class TestDescribeToolIntegration:
    def test_valid_action_id_returns_full_details(self):
        service, _ = _build_service()
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = service.describe("addr.validate", ctx)
        assert isinstance(result, ActionEntry)
        assert result.inputs_schema is not None
        assert len(result.examples) >= 1
        assert result.notes is not None

    def test_unknown_action_id_returns_not_found(self):
        service, _ = _build_service()
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = service.describe("does.not.exist", ctx)
        assert hasattr(result, "code")
        assert result.code == ErrorCode.NOT_FOUND

    def test_unentitled_action_returns_forbidden(self):
        service, _ = _build_service()
        ctx = PolicyContext(allowed_packs=["geocoding"], allowlist=[], denylist=[])
        result = service.describe("addr.validate", ctx)
        assert hasattr(result, "code")
        assert result.code == ErrorCode.FORBIDDEN

    def test_notes_field_present(self):
        service, _ = _build_service()
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = service.describe("addr.validate", ctx)
        assert isinstance(result, ActionEntry)
        assert result.notes == "Test notes"

