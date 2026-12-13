"""Offline unit tests for Pattern 3: One-Shot Coroutine Await wait_for (UC-03, RISK-07)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from ed_event_client.core.use_cases.event_bus import AsyncEventBus


@dataclass(frozen=True)
class StatusEvent:
    code: int


@pytest.mark.asyncio
async def test_wait_for_resolves_on_first_matching_event_and_cleans_up() -> None:
    bus = AsyncEventBus()

    waiter_task = asyncio.create_task(
        bus.wait_for(StatusEvent, predicate=lambda e: e.code == 200, timeout=1.0)
    )
    await asyncio.sleep(0)

    await bus.publish(StatusEvent(code=100))
    assert not waiter_task.done()

    await bus.publish(StatusEvent(code=200))
    result = await waiter_task
    assert result == StatusEvent(code=200)

    # Subsequent matching events do not affect resolved waiter and waiter registry is empty
    await bus.publish(StatusEvent(code=200))
    assert len(bus._waiters) == 0


@pytest.mark.asyncio
async def test_wait_for_timeout_raises_and_cleans_up_waiter_registry() -> None:
    bus = AsyncEventBus()

    with pytest.raises(TimeoutError):
        await bus.wait_for(StatusEvent, timeout=0.02)

    assert len(bus._waiters) == 0


@pytest.mark.asyncio
async def test_wait_for_cancellation_cleans_up_waiter_registry() -> None:
    bus = AsyncEventBus()

    waiter_task = asyncio.create_task(bus.wait_for(StatusEvent, timeout=5.0))
    await asyncio.sleep(0)
    assert len(bus._waiters) == 1

    waiter_task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await waiter_task

    assert len(bus._waiters) == 0


@pytest.mark.asyncio
async def test_wait_for_rejects_non_positive_timeout() -> None:
    bus = AsyncEventBus()
    with pytest.raises(ValueError, match="timeout must be > 0"):
        await bus.wait_for(StatusEvent, timeout=0.0)
