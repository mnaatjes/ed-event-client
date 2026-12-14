"""Offline end-to-end tests for EliteEventClient + ClientCoreStreamAdapter + ed-client-core."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from typing import Any

import pytest
from ed_models import JournalEvent, StatusTelemetry

from ed_event_client import (
    EventBusClosedError,
    StreamConfig,
    create_event_client,
)


class _FakeRawFrameStream:
    """In-memory RawFrameStreamProtocol yielding raw SSE JSON dicts 100% offline."""

    def __init__(self, frames: list[Mapping[str, Any]]) -> None:
        self._frames = frames

    async def open_stream(
        self,
        endpoint: str = "/api/v1/stream",
        topic: str | None = None,
    ) -> AsyncIterator[Mapping[str, Any]]:
        _ = (endpoint, topic)
        for frame in self._frames:
            await asyncio.sleep(0)
            yield frame


@pytest.mark.asyncio
async def test_elite_event_client_end_to_end_hydration_dedup_and_patterns() -> None:
    jump_frame: dict[str, Any] = {
        "timestamp": "2026-12-13T23:00:00Z",
        "event": "FSDJump",
        "StarSystem": "Sol",
        "SystemAddress": 10477373803,
        "StarPos": [0.0, 0.0, 0.0],
        "JumpDist": 12.5,
        "FuelUsed": 1.2,
        "FuelLevel": 30.8,
    }
    status_frame: dict[str, Any] = {
        "timestamp": "2026-12-13T23:00:01Z",
        "event": "Status",
        "Flags": 1,
        "Flags2": 0,
        "Pips": [4, 4, 4],
        "FireGroup": 0,
        "GuiFocus": 0,
    }

    # Include an intentional duplicate of jump_frame to verify SHA-256 deduplication
    fake_raw = _FakeRawFrameStream([jump_frame, jump_frame, status_frame])
    config = StreamConfig(base_url="http://offline.test", filter_historical=False)

    client = create_event_client(config=config, raw_stream=fake_raw)

    journal_seen: list[JournalEvent] = []
    status_seen: list[StatusTelemetry] = []

    @client.on(JournalEvent)
    async def on_journal(event: JournalEvent) -> None:
        journal_seen.append(event)

    async def on_status(event: StatusTelemetry) -> None:
        status_seen.append(event)

    handle = client.subscribe(StatusTelemetry, on_status)

    async with client:
        waited_status = await client.wait_for(StatusTelemetry, timeout=2.0)
        await client.drain(timeout=1.0)

    handle.unsubscribe()

    assert len(journal_seen) == 1, "Duplicate FSDJump frame must be suppressed by dedup_key"
    assert len(status_seen) == 1
    assert isinstance(waited_status, StatusTelemetry)
    assert client.is_closed is True
    assert client.is_running is False

    with pytest.raises(EventBusClosedError):
        client.subscribe(StatusTelemetry, on_status)


@pytest.mark.asyncio
async def test_elite_event_client_control_plane_opt_in_and_zero_journal_leakage() -> None:
    import json

    from ed_event_client import FileDeltaEvent, StreamConnectedEvent, TelemetryAuditEvent

    frames: list[Mapping[str, Any]] = [
        {"event": "connected"},
        {
            "topic": "telemetry.file_delta",
            "target": "Status.json",
            "action": "modified",
            "raw_hash": "deadbeef",
            "timestamp": "2026-12-14T00:01:00Z",
        },
        {
            "topic": "telemetry.audit",
            "timestamp": "2026-12-14T00:01:01Z",
            "payload": json.dumps(
                {
                    "timestamp": "2026-12-14T00:01:01Z",
                    "action": "line_quarantined",
                    "target_path": "/tmp/Journal.log",
                    "detail": "corrupt fragment",
                }
            ),
        },
        # Historical journal frame wrapped with fresh outer server timestamp -> dropped
        {
            "topic": "telemetry.journal",
            "timestamp": "2026-12-14T00:01:02Z",
            "payload": json.dumps(
                {
                    "timestamp": "2026-12-13T23:55:00Z",
                    "event": "Music",
                    "MusicTrack": "Exploration",
                }
            ),
        },
        # Live journal frame -> delivered
        {
            "topic": "telemetry.journal",
            "timestamp": "2026-12-14T00:01:05Z",
            "payload": json.dumps(
                {
                    "timestamp": "2026-12-14T00:01:05Z",
                    "event": "Music",
                    "MusicTrack": "NoTrack",
                }
            ),
        },
    ]

    config = StreamConfig(
        base_url="http://offline.test",
        filter_historical=True,
        since_timestamp="2026-12-14T00:01:00Z",
    )
    client = create_event_client(config=config, raw_stream=_FakeRawFrameStream(frames))

    journals: list[JournalEvent] = []
    deltas: list[FileDeltaEvent] = []
    audits: list[TelemetryAuditEvent] = []

    @client.on(JournalEvent)
    async def on_journal(event: JournalEvent) -> None:
        journals.append(event)

    @client.on(TelemetryAuditEvent, predicate=lambda a: a.action == "line_quarantined")
    async def on_audit(event: TelemetryAuditEvent) -> None:
        audits.append(event)

    async def on_delta(event: FileDeltaEvent) -> None:
        deltas.append(event)

    client.subscribe(FileDeltaEvent, on_delta)

    async with client:
        connected = await client.wait_for(StreamConnectedEvent, timeout=2.0)
        await asyncio.sleep(0.05)
        await client.drain(timeout=1.0)

    assert isinstance(connected, StreamConnectedEvent)
    assert len(deltas) == 1 and deltas[0].target == "Status.json"
    assert len(audits) == 1 and audits[0].action == "line_quarantined"
    assert len(journals) == 1
    assert getattr(journals[0], "MusicTrack", None) == "NoTrack"
