"""Unit tests for SchemaValidator."""

import pytest

from connector.services.schema_validator import SchemaValidator, ValidationResult


class TestSchemaValidator:
    def setup_method(self):
        self.validator = SchemaValidator()
        self.schema = {
            "$schema": "http://json-schema.org/draft-07/schema#",
            "type": "object",
            "required": ["address"],
            "properties": {
                "address": {"type": "string"},
                "country": {"type": "string", "default": "US"},
            },
            "additionalProperties": False,
        }

    def test_valid_args_pass(self):
        result = self.validator.validate({"address": "123 Main St"}, self.schema)
        assert result.valid is True
        assert result.unknown_fields == []
        assert result.missing_fields == []
        assert result.other_errors == []

    def test_unknown_field_rejected(self):
        result = self.validator.validate(
            {"address": "123 Main", "foo": "bar"}, self.schema
        )
        assert result.valid is False
        assert "foo" in result.unknown_fields

    def test_missing_required_field_rejected(self):
        result = self.validator.validate({"country": "US"}, self.schema)
        assert result.valid is False
        assert "address" in result.missing_fields

    def test_type_mismatch_rejected(self):
        result = self.validator.validate({"address": 12345}, self.schema)
        assert result.valid is False
        assert len(result.other_errors) > 0

    def test_schema_with_no_required_and_valid_args(self):
        schema = {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "additionalProperties": False,
        }
        result = self.validator.validate({"name": "test"}, schema)
        assert result.valid is True

