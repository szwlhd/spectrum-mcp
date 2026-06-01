"""Integration tests for spectrum_actions_execute tool.

Tests the full search -> describe -> execute flow via service layer.
"""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError
from connector.models.execute_result import ExecuteResult
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.describe_service import DescribeService
from connector.services.execute_service import ExecuteService
from connector.services.http_client import SpectrumHttpClient
from connector.services.schema_validator import SchemaValidator
from connector.services.scorer import LexicalScorer
from connector.services.search_service import SearchService
from connector.services.summariser import Summariser


def _make_entry(action_id: str, domain: str, keywords: list[str]) -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=f"Action {action_id}",
        description=f"Description for {action_id}.",
        keywords=keywords,
        inputs_schema={
            "type": "object",
            "required": ["address"],
            "properties": {"address": {"type": "string"}},
            "additionalProperties": False,
        },
        examples=[ActionExample(input={"address": "123 Main"}, output={"valid": True})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes="Test notes",
    )


def _build_services():
    catalog = ActionCatalog([
        _make_entry("addr.validate", "addressing", ["validate", "address"]),
        _make_entry("geo.reverse", "geocoding", ["reverse", "geocode"]),
    ])
    policy = PolicyFilter()
    search = SearchService(catalog=catalog, scorer=LexicalScorer(), policy=policy)
    describe = DescribeService(catalog=catalog, policy=policy)
    execute = ExecuteService(
        catalog=catalog,
        policy=policy,
        validator=SchemaValidator(),
        http_client=SpectrumHttpClient(),
        summariser=Summariser(),
    )
    return search, describe, execute, catalog


class TestExecuteToolIntegration:
    async def test_full_search_describe_execute_flow(self):
        """SC-002: end-to-end search -> describe -> execute using 3 tools."""
        search, describe, execute, _ = _build_services()
        ctx = PolicyContext(allowed_packs=["addressing", "geocoding"], allowlist=[], denylist=[])

        # Step 1: Search
        search_result = search.search("validate address", "", 6, ctx)
        assert hasattr(search_result, "matches")
        assert len(search_result.matches) > 0
        found_id = search_result.matches[0].action_id

        # Step 2: Describe
        describe_result = describe.describe(found_id, ctx)
        assert isinstance(describe_result, ActionEntry)
        assert describe_result.inputs_schema is not None

        # Step 3: Execute
        exec_result = await execute.execute(found_id, {"address": "1 Global View"}, ctx)
        assert isinstance(exec_result, ExecuteResult)
        assert exec_result.truncated is False
        assert exec_result.metadata.duration_ms >= 0

    async def test_forbidden_without_api_call(self):
        """SC-004: FORBIDDEN without upstream call."""
        _, _, execute, _ = _build_services()
        ctx = PolicyContext(allowed_packs=[], allowlist=[], denylist=["addr.validate"])
        result = await execute.execute("addr.validate", {"address": "test"}, ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.FORBIDDEN

    async def test_unknown_field_validation_error(self):
        """SC-005: VALIDATION_ERROR with unknown_fields detail."""
        _, _, execute, _ = _build_services()
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = await execute.execute("addr.validate", {"address": "test", "bogus": "field"}, ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.VALIDATION_ERROR
        assert "bogus" in result.details.get("unknown_fields", [])

    async def test_no_traceback_in_structured_errors(self):
        """SC-006: no Python traceback in responses."""
        _, _, execute, _ = _build_services()
        ctx = PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])
        result = await execute.execute("addr.validate", {"address": 12345}, ctx)
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.VALIDATION_ERROR
        # Ensure no traceback-like strings
        error_str = str(result.to_dict())
        assert "Traceback" not in error_str
        assert "File \"" not in error_str

