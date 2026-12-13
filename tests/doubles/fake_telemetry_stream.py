"""In-memory test double for TelemetryStreamPort enabling 100% offline unit tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable

from ed_event_client.core.ports.driven.telemetry_stream_port import TelemetryStreamPort


class FakeTelemetryStreamAdapter(TelemetryStreamPort):
    """In-memory TelemetryStreamPort yielding pre-seeded (event, dedup_key) items."""

    def __init__(self, items: Iterable[tuple[object, str | None]] = ()) -> None:
        self._items = list(items)

    async def stream_events(self) -> AsyncIterator[tuple[object, str | None]]:
        """Yield seeded (event, dedup_key) pairs sequentially."""
        for item in self._items:
            yield item
