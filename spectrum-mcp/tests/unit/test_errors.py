"""Unit tests for StructuredError and ErrorCode."""

import pytest

from connector.models.errors import ErrorCode, StructuredError


class TestErrorCode:
    def test_all_codes_exist(self):
        assert ErrorCode.NOT_FOUND == "NOT_FOUND"
        assert ErrorCode.FORBIDDEN == "FORBIDDEN"
        assert ErrorCode.VALIDATION_ERROR == "VALIDATION_ERROR"
        assert ErrorCode.UPSTREAM_ERROR == "UPSTREAM_ERROR"


class TestStructuredError:
    def test_to_dict_shape(self):
        err = StructuredError(
            code=ErrorCode.VALIDATION_ERROR,
            message="Something went wrong",
            details={"field": "goal"},
        )
        d = err.to_dict()
        assert "error" in d
        assert d["error"]["code"] == "VALIDATION_ERROR"
        assert d["error"]["message"] == "Something went wrong"
        assert d["error"]["details"] == {"field": "goal"}

    def test_all_codes_round_trip(self):
        for code in ErrorCode:
            err = StructuredError(code=code, message="test", details=None)
            d = err.to_dict()
            assert d["error"]["code"] == code.value

    def test_details_none_produces_null(self):
        err = StructuredError(
            code=ErrorCode.NOT_FOUND, message="not found", details=None
        )
        d = err.to_dict()
        assert d["error"]["details"] is None

