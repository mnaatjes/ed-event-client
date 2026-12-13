"""Driven adapter bridging ed-client-core HydratedStream into TelemetryStreamPort."""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections.abc import AsyncIterator

from ed_client_core import HydratedStream, RawFrameStreamProtocol, StreamConfig

from ed_event_client.core.ports.driven.telemetry_stream_port import TelemetryStreamPort


def compute_dedup_key(event: object) -> str:
    """Compute a deterministic SHA-256 deduplication key for a hydrated telemetry event."""
    type_name = type(event).__name__
    if dataclasses.is_dataclass(event) and not isinstance(event, type):
        payload = json.dumps(
            dataclasses.asdict(event),
            sort_keys=True,
            default=str,
            separators=(",", ":"),
        )
    else:
        payload = repr(event)
    raw = f"{type_name}:{payload}".encode()
    return hashlib.sha256(raw).hexdigest()


class ClientCoreStreamAdapter(TelemetryStreamPort):
    """Driven adapter reading hydrated JournalEvent/StatusTelemetry via ed-client-core."""

    def __init__(
        self,
        config: StreamConfig | None = None,
        *,
        raw_stream: RawFrameStreamProtocol | None = None,
    ) -> None:
        self._config = config or StreamConfig()
        self._raw_stream = raw_stream

    async def stream_events(self) -> AsyncIterator[tuple[object, str | None]]:
        """Yield ``(event, dedup_key)`` pairs from ``ed_client_core.HydratedStream``."""
        stream = HydratedStream(self._config, raw_stream=self._raw_stream)
        async for event in stream:
            yield event, compute_dedup_key(event)
