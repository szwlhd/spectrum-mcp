"""Unit tests for ActionCatalog class."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog


def _make_entry(action_id: str, domain: str = "testing") -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=f"Action {action_id}",
        description=f"Description for {action_id}",
        keywords=["test"],
        inputs_schema={"type": "object", "properties": {}},
        examples=[ActionExample(input={}, output={})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=None,
    )


class TestActionCatalog:
    def test_get_known_id(self):
        catalog = ActionCatalog([_make_entry("a.1"), _make_entry("a.2")])
        entry = catalog.get("a.1")
        assert entry is not None
        assert entry.action_id == "a.1"

    def test_get_unknown_id_returns_none(self):
        catalog = ActionCatalog([_make_entry("a.1")])
        assert catalog.get("does.not.exist") is None

    def test_all_returns_all_entries(self):
        entries = [_make_entry("a.1"), _make_entry("a.2"), _make_entry("a.3")]
        catalog = ActionCatalog(entries)
        result = catalog.all()
        assert len(result) == 3
        assert [e.action_id for e in result] == ["a.1", "a.2", "a.3"]

    def test_size_returns_correct_count(self):
        catalog = ActionCatalog([_make_entry("a.1"), _make_entry("a.2")])
        assert catalog.size() == 2

    def test_empty_catalog(self):
        catalog = ActionCatalog([])
        assert catalog.size() == 0
        assert catalog.all() == []
        assert catalog.get("anything") is None

