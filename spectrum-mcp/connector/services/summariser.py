"""Summariser - truncates large payloads.

Threshold: 4096 bytes (json.dumps byte length).
When exceeded, returns a summary with _summary key and first 3 items of any list.
"""

from __future__ import annotations

import json
from typing import Any


class Summariser:
    """Summarises large response payloads."""

    def __init__(self, threshold_bytes: int = 4096) -> None:
        self._threshold = threshold_bytes

    def summarise(self, payload: dict[str, Any] | list[Any]) -> tuple[dict[str, Any], bool]:
        """Return (payload_or_summary, was_truncated).

        If json.dumps(payload) exceeds threshold_bytes, returns a summary
        with a _summary key and truncated list values. Otherwise returns
        the original payload unchanged.

        Top-level arrays are wrapped as {"items": [...]} so downstream
        consumers always receive a dict.
        """
        # Normalise top-level arrays → dict so .items() never raises
        if isinstance(payload, list):
            payload = {"items": payload}

        raw = json.dumps(payload, default=str)
        if len(raw.encode("utf-8")) <= self._threshold:
            return payload, False

        # Build summary
        summary: dict[str, Any] = {}
        total_items = 0

        for key, value in payload.items():
            if isinstance(value, list):
                total_items += len(value)
                summary[key] = value[:3]
            else:
                summary[key] = value

        if total_items > 0:
            summary["_summary"] = (
                f"Response contained {total_items} records. Showing first 3."
            )
        else:
            summary["_summary"] = (
                f"Response exceeded {self._threshold} bytes and was truncated."
            )

        return summary, True

