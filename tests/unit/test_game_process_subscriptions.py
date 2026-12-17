"""Unit tests verifying typed GameProcessEvent subscriptions on EliteEventClient (ADR 0006)."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pytest

from ed_event_client import EliteEventClient, GameProcessEvent
from ed_event_client.core.ports.driven.telemetry_stream_port import TelemetryStreamPort
from ed_event_client.core.use_cases.event_bus import ProcessEventBusUseCase


class _FakeLifecycleStream(TelemetryStreamPort):
    """In-memory TelemetryStreamPort emitting scripted GameProcessEvent transitions."""

    def __init__(self, events: list[GameProcessEvent]) -> None:
        self._events = events

    async def stream_events(self) -> AsyncIterator[tuple[object, str | None]]:
        for idx, ev in enumerate(self._events):
            yield ev, f"lifecycle-{idx}"
            await asyncio.sleep(0)


@pytest.mark.asyncio
async def test_client_on_and_predicate_subscribe_game_process_event() -> None:
    """EliteEventClient dispatches GameProcessEvent to typed and predicate-filtered handlers."""
    launched = GameProcessEvent(
        state="RUNNING_ACTIVE",
        is_running=True,
        pid=20119,
        process_name="EliteDangerous64.exe",
        previous_state="STOPPED",
        timestamp="2026-12-17T01:33:51+00:00",
    )
    crashed = GameProcessEvent(
        state="STOPPED_CRASH_OR_KILL",
        is_running=False,
        pid=None,
        exit_reason="crash_or_force_kill",
        previous_state="RUNNING_ACTIVE",
        timestamp="2026-12-17T01:38:01+00:00",
    )

    bus = ProcessEventBusUseCase()
    client = EliteEventClient(
        event_bus=bus,
        telemetry_stream=_FakeLifecycleStream([launched, crashed]),
    )

    all_seen: list[GameProcessEvent] = []
    crashes_seen: list[GameProcessEvent] = []

    @client.on(GameProcessEvent)
    async def _on_any(ev: GameProcessEvent) -> None:
        all_seen.append(ev)

    async def _on_crash(ev: GameProcessEvent) -> None:
        crashes_seen.append(ev)

    client.subscribe(
        GameProcessEvent,
        _on_crash,
        predicate=lambda e: e.state == "STOPPED_CRASH_OR_KILL",
    )

    async with client:
        await asyncio.sleep(0.05)
        await client.drain(timeout=1.0)

    assert all_seen == [launched, crashed]
    assert crashes_seen == [crashed]


@pytest.mark.asyncio
async def test_client_wait_for_game_process_event() -> None:
    """EliteEventClient.wait_for resolves when a matching GameProcessEvent arrives."""
    clean_exit = GameProcessEvent(
        state="STOPPED_CLEAN",
        is_running=False,
        exit_reason="clean_shutdown",
        previous_state="RUNNING_ACTIVE",
        timestamp="2026-12-17T01:21:24+00:00",
    )
    bus = ProcessEventBusUseCase()
    client = EliteEventClient(
        event_bus=bus,
        telemetry_stream=_FakeLifecycleStream([clean_exit]),
    )

    waiter = asyncio.create_task(
        client.wait_for(
            GameProcessEvent,
            predicate=lambda e: e.state == "STOPPED_CLEAN",
            timeout=1.0,
        )
    )
    await asyncio.sleep(0)
    async with client:
        result = await waiter

    assert result == clean_exit
