"""Catalog loader — reads and validates actions.seed.json.

Fails fast with sys.exit(1) and descriptive stderr message on:
- File not found
- JSON parse error
- Duplicate action_id
- Missing required fields on any entry
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from connector.logging_config import get_logger
from connector.models.action_entry import ActionEntry, ActionExample, ActionMapping
from connector.models.catalog import ActionCatalog

logger = get_logger(__name__)


def _parse_entry(raw: dict[str, Any], index: int) -> ActionEntry:
    """Parse a single raw dict into an ActionEntry, raising on invalid data."""
    try:
        mapping_raw = raw.get("mapping", {})
        mapping = ActionMapping(
            operation=mapping_raw.get("operation", ""),
            method=mapping_raw.get("method"),
            path=mapping_raw.get("path"),
            op_name=mapping_raw.get("op_name"),
            param_prefix=mapping_raw.get("param_prefix"),
            response_key=mapping_raw.get("response_key"),
            body_builder=mapping_raw.get("body_builder"),
            soap_action=mapping_raw.get("soap_action"),
            soap_operation=mapping_raw.get("soap_operation"),
            soap_namespace=mapping_raw.get("soap_namespace"),
            response_xpath=mapping_raw.get("response_xpath"),
            soap_positional_args=mapping_raw.get("soap_positional_args", False),
        )

        examples_raw = raw.get("examples", [])
        examples = [
            ActionExample(input=ex.get("input", {}), output=ex.get("output", {}))
            for ex in examples_raw
        ]

        return ActionEntry(
            action_id=raw.get("action_id", ""),
            domain=raw.get("domain", ""),
            title=raw.get("title", ""),
            description=raw.get("description", ""),
            keywords=raw.get("keywords", []),
            inputs_schema=raw.get("inputs_schema", {}),
            examples=examples,
            mapping=mapping,
            notes=raw.get("notes"),
        )
    except (ValueError, TypeError, KeyError) as exc:
        action_id = raw.get("action_id", f"<entry index {index}>")
        logger.error("Invalid catalog entry '%s': %s", action_id, exc)
        sys.exit(1)


def load_catalog(path: str) -> ActionCatalog:
    """Load the Action Catalog from a JSON file.

    Exits with code 1 on any error — the server MUST NOT start in a degraded state.
    """
    catalog_path = Path(path)

    # File existence check
    if not catalog_path.exists():
        logger.error("Catalog file not found: %s", path)
        sys.exit(1)

    # JSON parse
    try:
        with open(catalog_path, "r", encoding="utf-8") as f:
            raw_entries = json.load(f)
    except json.JSONDecodeError as exc:
        logger.error("Malformed JSON in catalog file '%s': %s", path, exc)
        sys.exit(1)

    if not isinstance(raw_entries, list):
        logger.error("Catalog file must contain a JSON array, got %s", type(raw_entries).__name__)
        sys.exit(1)

    # Parse entries and check for duplicates
    entries: list[ActionEntry] = []
    seen_ids: set[str] = set()

    for i, raw in enumerate(raw_entries):
        entry = _parse_entry(raw, i)

        if entry.action_id in seen_ids:
            logger.error(
                "Duplicate action_id '%s' in catalog file '%s'",
                entry.action_id,
                path,
            )
            sys.exit(1)

        seen_ids.add(entry.action_id)
        entries.append(entry)

    logger.info(
        "Loaded %d catalog entries from %s (%d domains)",
        len(entries),
        path,
        len({e.domain for e in entries}),
    )

    return ActionCatalog(entries)

