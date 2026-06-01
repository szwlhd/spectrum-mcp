"""Unit tests for DescribeService."""

import pytest
from unittest.mock import MagicMock

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.describe_service import DescribeService


def _make_entry(action_id: str = "addr.validate", domain: str = "addressing", notes: str | None = "Some notes") -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title="Validate Address",
        description="Validates a US address.",
        keywords=["validate", "address"],
        inputs_schema={"type": "object", "properties": {"address": {"type": "string"}}},
        examples=[ActionExample(input={"address": "123 Main"}, output={"valid": True})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=notes,
    )


class TestDescribeService:
    def test_valid_entitled_action_returns_entry(self):
        entry = _make_entry(notes="Test notes")
        catalog = ActionCatalog([entry])
        service = DescribeService(catalog=catalog, policy=PolicyFilter())
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = service.describe("addr.validate", ctx)
        assert isinstance(result, ActionEntry)
        assert result.action_id == "addr.validate"
        assert result.notes == "Test notes"

    def test_unknown_action_id_returns_not_found(self):
        catalog = ActionCatalog([_make_entry()])
        service = DescribeService(catalog=catalog, policy=PolicyFilter())
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = service.describe("does.not.exist", ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.NOT_FOUND
        assert result.details["action_id"] == "does.not.exist"

    def test_unentitled_action_returns_forbidden(self):
        catalog = ActionCatalog([_make_entry()])
        service = DescribeService(catalog=catalog, policy=PolicyFilter())
        ctx = PolicyContext(allowed_packs=["geocoding"], allowlist=[], denylist=[])
        result = service.describe("addr.validate", ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.FORBIDDEN

    def test_policy_check_before_catalog_lookup(self):
        """Policy check should happen before catalog.get() to avoid info leaks."""
        mock_catalog = MagicMock(spec=ActionCatalog)
        # Catalog knows the action exists
        mock_catalog.get.return_value = _make_entry()
        mock_catalog.all.return_value = [_make_entry()]

        service = DescribeService(catalog=mock_catalog, policy=PolicyFilter())
        ctx = PolicyContext(allowed_packs=[], allowlist=[], denylist=["addr.validate"])

        result = service.describe("addr.validate", ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.FORBIDDEN

