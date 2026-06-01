"""Unit tests for catalog_loader.load_catalog."""

import json
import os
import tempfile

import pytest

from connector.services.catalog_loader import load_catalog


def _write_catalog(entries: list[dict], path: str) -> str:
    with open(path, "w") as f:
        json.dump(entries, f)
    return path


def _minimal_entry(**overrides) -> dict:
    defaults = {
        "action_id": "test.action",
        "domain": "testing",
        "title": "Test",
        "description": "Test action",
        "keywords": ["test"],
        "inputs_schema": {"type": "object", "properties": {}},
        "examples": [{"input": {}, "output": {}}],
        "mapping": {"operation": "mock", "method": None, "path": None, "op_name": None},
        "notes": None,
    }
    defaults.update(overrides)
    return defaults


class TestCatalogLoader:
    def test_happy_path_loads_catalog(self, tmp_path):
        path = str(tmp_path / "actions.json")
        _write_catalog(
            [_minimal_entry(action_id="a.1"), _minimal_entry(action_id="a.2")],
            path,
        )
        catalog = load_catalog(path)
        assert catalog.size() == 2
        assert catalog.get("a.1") is not None

    def test_missing_file_exits(self, tmp_path, capsys):
        with pytest.raises(SystemExit) as exc_info:
            load_catalog(str(tmp_path / "nonexistent.json"))
        assert exc_info.value.code != 0

    def test_malformed_json_exits(self, tmp_path, capsys):
        path = str(tmp_path / "bad.json")
        with open(path, "w") as f:
            f.write("{not valid json")
        with pytest.raises(SystemExit) as exc_info:
            load_catalog(path)
        assert exc_info.value.code != 0

    def test_duplicate_action_id_exits(self, tmp_path):
        path = str(tmp_path / "dup.json")
        _write_catalog(
            [_minimal_entry(action_id="dup.1"), _minimal_entry(action_id="dup.1")],
            path,
        )
        with pytest.raises(SystemExit) as exc_info:
            load_catalog(path)
        assert exc_info.value.code != 0

    def test_missing_required_field_exits(self, tmp_path):
        path = str(tmp_path / "missing.json")
        entry = _minimal_entry()
        del entry["action_id"]
        _write_catalog([entry], path)
        with pytest.raises(SystemExit) as exc_info:
            load_catalog(path)
        assert exc_info.value.code != 0

    def test_soap_entry_loads_all_fields(self, tmp_path):
        """T074: SOAP action entry loads all new mapping fields correctly."""
        soap_entry = _minimal_entry(
            action_id="mgmt.test.version",
            domain="management",
            mapping={
                "operation": "soap",
                "method": "POST",
                "path": "/managers/TestService",
                "op_name": None,
                "soap_action": "http://test.com/getVersionInfo",
                "soap_operation": "getVersionInfo",
                "soap_namespace": "http://test.com/",
                "response_xpath": "return",
                "param_prefix": None,
                "response_key": None,
                "body_builder": None,
            },
        )
        path = str(tmp_path / "soap.json")
        _write_catalog([soap_entry], path)
        catalog = load_catalog(path)
        entry = catalog.get("mgmt.test.version")
        assert entry is not None
        assert entry.mapping.operation == "soap"
        assert entry.mapping.soap_action == "http://test.com/getVersionInfo"
        assert entry.mapping.soap_operation == "getVersionInfo"
        assert entry.mapping.soap_namespace == "http://test.com/"
        assert entry.mapping.response_xpath == "return"
        assert entry.mapping.path == "/managers/TestService"

    def test_soap_entry_without_optional_soap_action(self, tmp_path):
        """SOAP entry loads correctly when soap_action is null."""
        soap_entry = _minimal_entry(
            action_id="mgmt.test.noaction",
            domain="management",
            mapping={
                "operation": "soap",
                "method": "POST",
                "path": "/managers/TestService",
                "op_name": None,
                "soap_operation": "getInfo",
                "soap_namespace": "http://test.com/",
            },
        )
        path = str(tmp_path / "soap2.json")
        _write_catalog([soap_entry], path)
        catalog = load_catalog(path)
        entry = catalog.get("mgmt.test.noaction")
        assert entry is not None
        assert entry.mapping.soap_action is None
        assert entry.mapping.response_xpath is None
