"""Integration tests for startup failure scenarios (SC-008)."""

import json
import subprocess
import sys
import time

import pytest


def _run_connector(env_override: dict) -> subprocess.CompletedProcess:
    """Run the connector as a subprocess with a custom catalog path."""
    import os
    env = os.environ.copy()
    env.update(env_override)
    return subprocess.run(
        [sys.executable, "-c", "from connector.services.catalog_loader import load_catalog; load_catalog('" + env_override.get("SPECTRUM_CATALOG_PATH", "/tmp/nonexistent.json") + "')"],
        capture_output=True,
        text=True,
        timeout=5,
        env=env,
        cwd=str(__import__("pathlib").Path(__file__).parent.parent.parent),
    )


class TestStartupFailure:
    def test_missing_seed_file_exits_nonzero(self, tmp_path):
        result = _run_connector({"SPECTRUM_CATALOG_PATH": str(tmp_path / "nonexistent.json")})
        assert result.returncode != 0

    def test_malformed_json_exits_nonzero(self, tmp_path):
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("{not valid json")
        result = _run_connector({"SPECTRUM_CATALOG_PATH": str(bad_file)})
        assert result.returncode != 0

    def test_duplicate_action_id_exits_nonzero(self, tmp_path):
        dup_file = tmp_path / "dup.json"
        entry = {
            "action_id": "dup.1", "domain": "test", "title": "Test",
            "description": "Test", "keywords": ["test"],
            "inputs_schema": {"type": "object", "properties": {}},
            "examples": [{"input": {}, "output": {}}],
            "mapping": {"operation": "mock", "method": None, "path": None, "op_name": None},
            "notes": None,
        }
        dup_file.write_text(json.dumps([entry, entry]))
        result = _run_connector({"SPECTRUM_CATALOG_PATH": str(dup_file)})
        assert result.returncode != 0

    def test_missing_required_field_exits_nonzero(self, tmp_path):
        bad_file = tmp_path / "missing_field.json"
        entry = {
            "domain": "test", "title": "Test",
            "description": "Test", "keywords": ["test"],
            "inputs_schema": {"type": "object", "properties": {}},
            "examples": [{"input": {}, "output": {}}],
            "mapping": {"operation": "mock", "method": None, "path": None, "op_name": None},
        }
        bad_file.write_text(json.dumps([entry]))
        result = _run_connector({"SPECTRUM_CATALOG_PATH": str(bad_file)})
        assert result.returncode != 0

