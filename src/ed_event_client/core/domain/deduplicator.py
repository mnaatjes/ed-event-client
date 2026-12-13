"""Bounded O(1) LRU deduplicator preventing duplicate event dispatch and memory leaks."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field

from ed_event_client.core.domain.exceptions import DomainValidationError


@dataclass
class BoundedDeduplicator:
    """Fixed-capacity O(1) LRU cache tracking recently dispatched deduplication keys."""

    max_size: int = 10_000
    _seen: OrderedDict[str, None] = field(default_factory=OrderedDict, init=False, repr=False)

    def __post_init__(self) -> None:
        if self.max_size < 1:
            raise DomainValidationError(f"max_size must be >= 1, got {self.max_size}")

    def check_and_record(self, key: str) -> bool:
        """Return True if key was already seen; otherwise record it and return False."""
        if key in self._seen:
            self._seen.move_to_end(key)
            return True
        self._seen[key] = None
        if len(self._seen) > self.max_size:
            self._seen.popitem(last=False)
        return False

    def clear(self) -> None:
        """Remove all recorded deduplication keys."""
        self._seen.clear()

    def __len__(self) -> int:
        return len(self._seen)
