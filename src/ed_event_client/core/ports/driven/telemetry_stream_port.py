"""Driven (outbound / secondary) port contract for live telemetry event streaming."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ed_event_client.core.domain.subscription import EventStreamIterator
from ed_event_client.core.ports.base import DrivenPort


@runtime_checkable
class TelemetryStreamPort(DrivenPort, Protocol):
    """Outbound port yielding hydrated telemetry event objects paired with dedup keys."""

    def stream_events(self) -> EventStreamIterator:
        """Yield ``(event, dedup_key)`` tuples from an asynchronous telemetry stream."""
        ...
