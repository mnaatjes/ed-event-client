"""Offline unit tests for Pattern 2: Dynamic subscribe/unsubscribe lifecycle (UC-02, RISK-04)."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from ed_event_client.core.domain.subscription import SubscriptionHandle
from ed_event_client.core.use_cases.event_bus import AsyncEventBus


@dataclass(frozen=True)
class PingEvent:
    seq: int


@pytest.mark.asyncio
async def test_dynamic_subscribe_unsubscribe_and_idempotency() -> None:
    bus = AsyncEventBus()
    received: list[int] = []

    async def handler(event: PingEvent) -> None:
        received.append(event.seq)

    handle = bus.subscribe(PingEvent, handler)
    assert bool(handle.is_active) is True

    await bus.publish(PingEvent(seq=1))
    await bus.drain()
    assert received == [1]

    handle.unsubscribe()
    assert bool(handle.is_active) is False
    # Calling unsubscribe repeatedly is a safe idempotent no-op
    handle.unsubscribe()
    handle.unsubscribe()

    await bus.publish(PingEvent(seq=2))
    await bus.drain()
    assert received == [1]


@pytest.mark.asyncio
async def test_dynamic_handle_sync_and_async_context_managers() -> None:
    bus = AsyncEventBus()
    received: list[int] = []

    async def handler(event: PingEvent) -> None:
        received.append(event.seq)

    with bus.subscribe(PingEvent, handler) as sync_handle:
        assert bool(sync_handle.is_active) is True
        await bus.publish(PingEvent(seq=10))
        await bus.drain()
    assert bool(sync_handle.is_active) is False

    await bus.publish(PingEvent(seq=11))
    await bus.drain()
    assert received == [10]

    async with bus.subscribe(PingEvent, handler) as async_handle:
        assert bool(async_handle.is_active) is True
        await bus.publish(PingEvent(seq=20))
        await bus.drain()
    assert bool(async_handle.is_active) is False

    await bus.publish(PingEvent(seq=21))
    await bus.drain()
    assert received == [10, 20]


@pytest.mark.asyncio
async def test_self_unsubscribe_during_active_fanout_is_snapshot_safe() -> None:
    bus = AsyncEventBus()
    seen_self: list[int] = []
    seen_sibling: list[int] = []
    handle_box: list[SubscriptionHandle] = []

    async def self_unsubscribing_cb(event: PingEvent) -> None:
        seen_self.append(event.seq)
        handle_box[0].unsubscribe()

    async def sibling_cb(event: PingEvent) -> None:
        seen_sibling.append(event.seq)

    handle_box.append(bus.subscribe(PingEvent, self_unsubscribing_cb))
    bus.subscribe(PingEvent, sibling_cb)

    await bus.publish(PingEvent(seq=1))
    await bus.drain()
    await bus.publish(PingEvent(seq=2))
    await bus.drain()

    assert seen_self == [1]
    assert seen_sibling == [1, 2]
