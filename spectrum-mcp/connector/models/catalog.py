"""ActionCatalog — in-memory registry of ActionEntry objects."""

from __future__ import annotations

from connector.models.action_entry import ActionEntry


class ActionCatalog:
    """Holds all loaded ActionEntry objects, keyed by action_id.

    Constructed via catalog_loader.load_catalog(). Direct instantiation
    is only used in tests.
    """

    def __init__(self, entries: list[ActionEntry]) -> None:
        self._entries: dict[str, ActionEntry] = {}
        for entry in entries:
            self._entries[entry.action_id] = entry

    def get(self, action_id: str) -> ActionEntry | None:
        """Return the entry for the given action_id, or None."""
        return self._entries.get(action_id)

    def all(self) -> list[ActionEntry]:
        """Return all entries in insertion order."""
        return list(self._entries.values())

    def size(self) -> int:
        """Return the number of entries in the catalog."""
        return len(self._entries)

