"""Unit tests for LexicalScorer."""

import pytest

from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.services.scorer import LexicalScorer


def _make_entry(
    action_id: str = "test.action",
    domain: str = "addressing",
    title: str = "Validate Address",
    description: str = "Validates a US postal address.",
    keywords: list[str] | None = None,
) -> ActionEntry:
    return ActionEntry(
        action_id=action_id,
        domain=domain,
        title=title,
        description=description,
        keywords=keywords or ["validate", "address", "postal"],
        inputs_schema={"type": "object", "properties": {}},
        examples=[ActionExample(input={}, output={})],
        mapping=ActionMapping(operation="mock", method=None, path=None, op_name=None),
        notes=None,
    )


class TestLexicalScorer:
    def setup_method(self):
        self.scorer = LexicalScorer()

    def test_keyword_match_returns_positive_confidence(self):
        action = _make_entry(keywords=["validate", "address"])
        score = self.scorer.score("validate an address", action)
        assert score > 0.0

    def test_title_match_contributes(self):
        action = _make_entry(title="Validate Address", keywords=["xyz"])
        score = self.scorer.score("validate address", action)
        assert score > 0.0

    def test_description_match_contributes(self):
        action = _make_entry(
            title="Something Else",
            keywords=["xyz"],
            description="Validates a US postal address",
        )
        score = self.scorer.score("validates postal", action)
        assert score > 0.0

    def test_domain_hint_boosts_matching_domain(self):
        action = _make_entry(domain="addressing")
        score_no_hint = self.scorer.score("validate address", action)
        score_with_hint = self.scorer.score(
            "validate address", action, domain_hint="addressing"
        )
        assert score_with_hint > score_no_hint

    def test_domain_hint_no_boost_when_not_matching(self):
        action = _make_entry(domain="addressing")
        score_no_hint = self.scorer.score("validate address", action)
        score_wrong_hint = self.scorer.score(
            "validate address", action, domain_hint="geocoding"
        )
        assert score_wrong_hint == score_no_hint

    def test_zero_overlap_returns_zero(self):
        action = _make_entry(
            title="Batch Geocode",
            keywords=["batch", "geocode"],
            description="Geocodes addresses in bulk",
        )
        score = self.scorer.score("quantum physics simulation", action)
        assert score == 0.0

    def test_confidence_in_range(self):
        action = _make_entry()
        for goal in ["validate", "address postal us", "something completely unrelated", ""]:
            score = self.scorer.score(goal, action)
            assert 0.0 <= score <= 1.0, f"Score {score} out of range for goal '{goal}'"

