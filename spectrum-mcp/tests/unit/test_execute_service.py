"""Unit tests for ExecuteService."""

import pytest
from unittest.mock import MagicMock, AsyncMock

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode, StructuredError, UpstreamError
from connector.models.execute_result import ExecuteResult
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.execute_service import ExecuteService
from connector.services.schema_validator import SchemaValidator, ValidationResult
from connector.services.summariser import Summariser


def _make_entry(action_id: str = "addr.validate", domain: str = "addressing", operation: str = "mock") -> ActionEntry:
    mapping_kwargs = {"operation": operation, "method": None, "path": None, "op_name": None}
    if operation == "rest":
        mapping_kwargs["method"] = "POST"
        mapping_kwargs["path"] = "/v1/test"
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title="Test Action",
        description="Test",
        keywords=["test"],
        inputs_schema={
            "type": "object",
            "required": ["address"],
            "properties": {"address": {"type": "string"}},
            "additionalProperties": False,
        },
        examples=[ActionExample(input={"address": "123"}, output={"valid": True})],
        mapping=ActionMapping(**mapping_kwargs),
        notes=None,
    )


def _make_service(
    entries=None,
    policy=None,
    validator=None,
    http_client=None,
    summariser=None,
):
    if entries is None:
        entries = [_make_entry()]
    catalog = ActionCatalog(entries)
    return ExecuteService(
        catalog=catalog,
        policy=policy or PolicyFilter(),
        validator=validator or SchemaValidator(),
        http_client=http_client or MagicMock(),
        summariser=summariser or Summariser(),
    )


def _entitled_ctx():
    return PolicyContext(allowed_packs=["addressing"], allowlist=[], denylist=[])


def _denied_ctx():
    return PolicyContext(allowed_packs=[], allowlist=[], denylist=["addr.validate"])


class TestExecuteService:
    async def test_forbidden_before_validation(self):
        """C2: SchemaValidator.validate MUST NOT be called when policy is FORBIDDEN."""
        mock_validator = MagicMock(spec=SchemaValidator)
        service = _make_service(validator=mock_validator)
        result = await service.execute("addr.validate", {"address": "123"}, _denied_ctx())
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.FORBIDDEN
        mock_validator.validate.assert_not_called()

    async def test_valid_mock_execute_returns_result(self):
        mock_http = AsyncMock()
        mock_http.call.return_value = {"valid": True, "standardised": "123 MAIN ST"}
        service = _make_service(http_client=mock_http)
        result = await service.execute("addr.validate", {"address": "123"}, _entitled_ctx())
        assert isinstance(result, ExecuteResult)
        assert result.truncated is False
        assert result.action_id == "addr.validate"

    async def test_large_payload_summarised(self):
        # Create a payload > 4096 bytes
        big_payload = {"records": [{"data": "x" * 500} for _ in range(20)]}
        mock_http = AsyncMock()
        mock_http.call.return_value = big_payload
        service = _make_service(http_client=mock_http)
        result = await service.execute("addr.validate", {"address": "123"}, _entitled_ctx())
        assert isinstance(result, ExecuteResult)
        assert result.truncated is True

    async def test_unknown_field_returns_validation_error(self):
        service = _make_service()
        result = await service.execute("addr.validate", {"address": "123", "foo": "bar"}, _entitled_ctx())
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.VALIDATION_ERROR
        assert "foo" in result.details.get("unknown_fields", [])

    async def test_http_failure_returns_upstream_error(self):
        mock_http = AsyncMock()
        mock_http.call.side_effect = Exception("Connection refused")
        service = _make_service(http_client=mock_http)
        result = await service.execute("addr.validate", {"address": "123"}, _entitled_ctx())
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.UPSTREAM_ERROR

    async def test_unrecognised_operation_returns_upstream_error(self):
        """Edge case: unknown mapping.operation."""
        # We test via the http_client raising for unknown ops
        mock_http = AsyncMock()
        mock_http.call.side_effect = UpstreamError(StructuredError(
            code=ErrorCode.UPSTREAM_ERROR,
            message="Unrecognised operation",
            details={"operation": "unknown"},
        ))
        service = _make_service(http_client=mock_http)
        result = await service.execute("addr.validate", {"address": "123"}, _entitled_ctx())
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.UPSTREAM_ERROR

    async def test_not_found_action(self):
        service = _make_service()
        result = await service.execute("does.not.exist", {"address": "123"}, _entitled_ctx())
        assert isinstance(result, StructuredError)
        assert result.code == ErrorCode.NOT_FOUND

