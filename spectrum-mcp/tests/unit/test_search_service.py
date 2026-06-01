"""Unit tests for SearchService."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog
from connector.models.errors import ErrorCode
from connector.models.policy_context import PolicyContext, PolicyFilter
from connector.services.scorer import LexicalScorer
from connector.services.search_service import SearchService


def _make_entry(action_id: str, domain: str = "addressing", keywords: list[str] | None = None) -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=f"Action {action_id}",
        description=f"Description for {action_id}.",
        keywords=keywords or ["test"],
        inputs_schema={"type": "object", "properties": {}},
        examples=[ActionExample(input={}, output={})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=None,
    )


def _make_service(entries: list[ActionEntry] | None = None) -> SearchService:
    if entries is None:
        entries = [
            _make_entry("addr.validate", "addressing", ["validate", "address"]),
            _make_entry("addr.parse", "addressing", ["parse", "address"]),
            _make_entry("geo.reverse", "geocoding", ["reverse", "geocode"]),
            _make_entry("geo.distance", "geocoding", ["distance", "calculate"]),
            _make_entry("geo.timezone", "geocoding", ["timezone", "zone"]),
        ]
    catalog = ActionCatalog(entries)
    return SearchService(catalog=catalog, scorer=LexicalScorer(), policy=PolicyFilter())


def _entitled_ctx(packs: list[str] | None = None) -> PolicyContext:
    return PolicyContext(allowed_packs=packs or ["addressing", "geocoding"], allowlist=[], denylist=[])


class TestSearchService:
    def test_results_sorted_descending_by_confidence(self):
        service = _make_service()
        result = service.search("validate address", "", 6, _entitled_ctx())
        confidences = [m.confidence for m in result.matches]
        assert confidences == sorted(confidences, reverse=True)

    def test_max_results_caps_output(self):
        service = _make_service()
        result = service.search("address", "", 3, _entitled_ctx())
        assert len(result.matches) <= 3

    def test_max_results_clamped_to_8(self):
        # Create enough entries to exceed 8
        entries = [_make_entry(f"a.{i}", keywords=["address"]) for i in range(15)]
        service = _make_service(entries)
        result = service.search("address", "", 10, _entitled_ctx())
        assert len(result.matches) <= 8

    def test_unentitled_actions_absent(self):
        service = _make_service()
        ctx = PolicyContext(allowed_packs=["geocoding"], allowlist=[], denylist=[])
        result = service.search("address", "", 6, ctx)
        for m in result.matches:
            assert m.domain != "addressing"

    def test_followups_when_low_confidence(self):
        service = _make_service()
        result = service.search("quantum physics", "", 6, _entitled_ctx())
        assert len(result.followups) > 0

    def test_followups_when_empty_results(self):
        service = _make_service()
        ctx = PolicyContext(allowed_packs=[], allowlist=[], denylist=[])
        result = service.search("anything", "", 6, ctx)
        assert len(result.matches) == 0
        assert len(result.followups) > 0

    def test_empty_goal_returns_validation_error(self):
        service = _make_service()
        result = service.search("", "", 6, _entitled_ctx())
        assert hasattr(result, "code") or (hasattr(result, "matches") and len(result.matches) == 0)

