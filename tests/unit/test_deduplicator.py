"""Offline unit tests for BoundedDeduplicator (RISK-05)."""

from __future__ import annotations

import pytest

from ed_event_client.core.domain.deduplicator import BoundedDeduplicator
from ed_event_client.core.domain.exceptions import DomainValidationError


def test_deduplicator_rejects_non_positive_max_size() -> None:
    with pytest.raises(DomainValidationError):
        BoundedDeduplicator(max_size=0)
    with pytest.raises(DomainValidationError):
        BoundedDeduplicator(max_size=-5)


def test_deduplicator_detects_first_seen_and_duplicates() -> None:
    dedup = BoundedDeduplicator(max_size=3)
    assert dedup.max_size == 3
    assert dedup.check_and_record("k1") is False
    assert dedup.check_and_record("k1") is True
    assert len(dedup) == 1


def test_deduplicator_evicts_least_recently_used_at_capacity() -> None:
    dedup = BoundedDeduplicator(max_size=2)
    assert dedup.check_and_record("a") is False
    assert dedup.check_and_record("b") is False
    # Refresh "a" so "b" becomes least recently used
    assert dedup.check_and_record("a") is True
    # Adding "c" evicts "b"
    assert dedup.check_and_record("c") is False
    assert len(dedup) == 2
    assert dedup.check_and_record("a") is True
    assert dedup.check_and_record("b") is False


def test_deduplicator_clear_resets_state() -> None:
    dedup = BoundedDeduplicator(max_size=5)
    assert dedup.check_and_record("x") is False
    dedup.clear()
    assert len(dedup) == 0
    assert dedup.check_and_record("x") is False
