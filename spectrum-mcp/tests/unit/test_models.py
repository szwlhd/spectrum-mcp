"""Unit tests for ActionEntry, ActionExample, ActionMapping models."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping


def _valid_mapping(**overrides):
    defaults = {"operation": "mock", "method": None, "path": None, "op_name": None}
    defaults.update(overrides)
    return ActionMapping(**defaults)


def _valid_example():
    return ActionExample(input={"address": "123 Main St"}, output={"valid": True})


def _valid_entry(**overrides):
    defaults = {
        "action_id": "test.action",
        "domain": "testing",
        "title": "Test Action",
        "description": "A test action for unit tests.",
        "keywords": ["test", "unit"],
        "inputs_schema": {
            "type": "object",
            "properties": {"address": {"type": "string"}},
        },
        "examples": [_valid_example()],
        "mapping": _valid_mapping(),
        "notes": None,
    }
    defaults.update(overrides)
    return ActionEntry(**defaults)


class TestActionEntry:
    def test_valid_entry_constructs(self):
        entry = _valid_entry()
        assert entry.action_id == "test.action"
        assert entry.domain == "testing"

    def test_missing_action_id_raises(self):
        with pytest.raises(ValueError, match="action_id"):
            _valid_entry(action_id="")

    def test_empty_keywords_raises(self):
        with pytest.raises(ValueError, match="keywords"):
            _valid_entry(keywords=[])

    def test_empty_examples_raises(self):
        with pytest.raises(ValueError, match="examples"):
            _valid_entry(examples=[])

    def test_empty_inputs_schema_raises(self):
        with pytest.raises(ValueError, match="inputs_schema"):
            _valid_entry(inputs_schema={})

    def test_notes_accepts_none(self):
        entry = _valid_entry(notes=None)
        assert entry.notes is None

    def test_notes_accepts_string(self):
        entry = _valid_entry(notes="Some helpful notes")
        assert entry.notes == "Some helpful notes"


class TestActionMapping:
    def test_invalid_operation_raises(self):
        with pytest.raises(ValueError, match="operation"):
            ActionMapping(
                operation="unknown", method=None, path=None, op_name=None
            )

    def test_rest_without_method_raises(self):
        with pytest.raises(ValueError, match="method"):
            ActionMapping(
                operation="rest", method=None, path="/v1/test", op_name=None
            )

    def test_rest_without_path_raises(self):
        with pytest.raises(ValueError, match="path"):
            ActionMapping(
                operation="rest", method="POST", path=None, op_name=None
            )

    def test_rest_with_method_and_path_ok(self):
        m = ActionMapping(
            operation="rest", method="POST", path="/v1/test", op_name=None
        )
        assert m.operation == "rest"

    def test_graphql_without_op_name_raises(self):
        with pytest.raises(ValueError, match="op_name"):
            ActionMapping(
                operation="graphql", method=None, path=None, op_name=None
            )

    def test_mock_needs_nothing(self):
        m = ActionMapping(
            operation="mock", method=None, path=None, op_name=None
        )
        assert m.operation == "mock"

    def test_soap_valid_mapping(self):
        m = ActionMapping(
            operation="soap", method="POST", path="/managers/TestService",
            op_name=None, soap_operation="getInfo", soap_namespace="http://test.com/"
        )
        assert m.operation == "soap"
        assert m.soap_operation == "getInfo"
        assert m.soap_namespace == "http://test.com/"

    def test_soap_missing_soap_operation_raises(self):
        with pytest.raises(ValueError, match="soap_operation"):
            ActionMapping(
                operation="soap", method="POST", path="/managers/TestService",
                op_name=None, soap_namespace="http://test.com/"
            )

    def test_soap_missing_soap_namespace_raises(self):
        with pytest.raises(ValueError, match="soap_namespace"):
            ActionMapping(
                operation="soap", method="POST", path="/managers/TestService",
                op_name=None, soap_operation="getInfo"
            )

    def test_soap_missing_path_raises(self):
        with pytest.raises(ValueError, match="path is required"):
            ActionMapping(
                operation="soap", method="POST", path=None,
                op_name=None, soap_operation="getInfo", soap_namespace="http://test.com/"
            )

    def test_soap_optional_fields_default_none(self):
        m = ActionMapping(
            operation="soap", method="POST", path="/managers/TestService",
            op_name=None, soap_operation="getInfo", soap_namespace="http://test.com/"
        )
        assert m.soap_action is None
        assert m.response_xpath is None
