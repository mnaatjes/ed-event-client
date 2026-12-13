"""Offline unit tests for fault isolation, resource bounds, dedup, lifecycle, and logging."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import pytest

from ed_event_client.core.domain.exceptions import (
    DomainValidationError,
    EventBusClosedError,
)
from ed_event_client.core.use_cases.event_bus import AsyncEventBus


@dataclass(frozen=True)
class MetricEvent:
    name: str


@pytest.mark.asyncio
async def test_mixed_pattern_fanout_delivers_to_decorator_dynamic_and_waiter() -> None:
    bus = AsyncEventBus()
    seen_on: list[str] = []
    seen_sub: list[str] = []

    @bus.on(MetricEvent)
    async def on_cb(event: MetricEvent) -> None:
        seen_on.append(event.name)

    async def sub_cb(event: MetricEvent) -> None:
        seen_sub.append(event.name)

    bus.subscribe(MetricEvent, sub_cb)
    waiter_task = asyncio.create_task(bus.wait_for(MetricEvent, timeout=1.0))
    await asyncio.sleep(0)

    count = await bus.publish(MetricEvent(name="cpu"))
    await bus.drain()
    waited = await waiter_task

    assert count == 3
    assert seen_on == ["cpu"]
    assert seen_sub == ["cpu"]
    assert waited == MetricEvent(name="cpu")
    assert len(bus._background_tasks) == 0


@pytest.mark.asyncio
async def test_callback_and_predicate_exceptions_are_isolated_and_logged_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = AsyncEventBus()
    healthy_seen: list[str] = []

    def broken_predicate(event: MetricEvent) -> bool:
        raise RuntimeError(f"predicate boom on {event.name}")

    async def broken_callback(event: MetricEvent) -> None:
        raise RuntimeError(f"callback boom on {event.name}")

    async def healthy_callback(event: MetricEvent) -> None:
        healthy_seen.append(event.name)

    bus.subscribe(MetricEvent, healthy_callback, predicate=broken_predicate)
    bus.subscribe(MetricEvent, broken_callback)
    bus.subscribe(MetricEvent, healthy_callback)

    with caplog.at_level(logging.ERROR, logger="ed_event_client"):
        await bus.publish(MetricEvent(name="mem"))
        await bus.drain()

    assert healthy_seen == ["mem"]
    error_messages = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any("Predicate raised unhandled exception" in m for m in error_messages)
    assert any("Unhandled exception in callback" in m for m in error_messages)


@pytest.mark.asyncio
async def test_dedup_key_suppresses_duplicate_fanout() -> None:
    bus = AsyncEventBus()
    seen: list[str] = []

    @bus.on(MetricEvent)
    async def on_metric(event: MetricEvent) -> None:
        seen.append(event.name)

    first = await bus.publish(MetricEvent(name="e1"), dedup_key="evt-1")
    second = await bus.publish(MetricEvent(name="e1"), dedup_key="evt-1")
    await bus.drain()

    assert first == 1
    assert second == 0
    assert seen == ["e1"]


@pytest.mark.asyncio
async def test_callback_timeout_cancels_stuck_callback_and_logs_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = AsyncEventBus(callback_timeout=0.03)
    finished = False

    async def stuck_callback(event: MetricEvent) -> None:
        nonlocal finished
        _ = event
        await asyncio.sleep(5.0)
        finished = True

    bus.subscribe(MetricEvent, stuck_callback)

    with caplog.at_level(logging.WARNING, logger="ed_event_client"):
        await bus.publish(MetricEvent(name="hang"))
        await bus.drain(timeout=1.0)

    assert finished is False
    assert len(bus._background_tasks) == 0
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("exceeded callback_timeout" in m for m in warnings)


@pytest.mark.asyncio
async def test_max_concurrent_tasks_sheds_excess_dispatches_with_warning(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = AsyncEventBus(max_concurrent_tasks=1)
    gate = asyncio.Event()
    started = asyncio.Event()
    completed: list[str] = []

    async def slow_cb(event: MetricEvent) -> None:
        started.set()
        await gate.wait()
        completed.append(event.name)

    bus.subscribe(MetricEvent, slow_cb)

    with caplog.at_level(logging.WARNING, logger="ed_event_client"):
        first = await bus.publish(MetricEvent(name="first"))
        await started.wait()
        second = await bus.publish(MetricEvent(name="second"))
        gate.set()
        await bus.drain(timeout=1.0)

    assert first == 1
    assert second == 0
    assert completed == ["first"]
    warnings = [r.getMessage() for r in caplog.records if r.levelno == logging.WARNING]
    assert any("Shedding dispatch" in m for m in warnings)


@pytest.mark.asyncio
async def test_drain_timeout_cancels_stragglers_and_close_rejects_new_operations(
    caplog: pytest.LogCaptureFixture,
) -> None:
    bus = AsyncEventBus()

    async def forever_cb(event: MetricEvent) -> None:
        _ = event
        await asyncio.sleep(10.0)

    bus.subscribe(MetricEvent, forever_cb)
    waiter_task = asyncio.create_task(
        bus.wait_for(MetricEvent, predicate=lambda e: e.name == "never", timeout=10.0)
    )
    await asyncio.sleep(0)

    await bus.publish(MetricEvent(name="slow"))

    with caplog.at_level(logging.WARNING, logger="ed_event_client"):
        await bus.close(drain_timeout=0.02)

    assert bus.is_closed is True
    assert len(bus._background_tasks) == 0
    assert len(bus._waiters) == 0

    with pytest.raises(asyncio.CancelledError):
        await waiter_task

    # Idempotent second close
    await bus.close()

    with pytest.raises(EventBusClosedError):
        await bus.publish(MetricEvent(name="after_close"))
    with pytest.raises(EventBusClosedError):
        bus.subscribe(MetricEvent, forever_cb)
    with pytest.raises(EventBusClosedError):
        await bus.wait_for(MetricEvent, timeout=0.1)


def test_event_bus_constructor_validates_resource_bounds() -> None:
    with pytest.raises(DomainValidationError):
        AsyncEventBus(max_concurrent_tasks=0)
    with pytest.raises(DomainValidationError):
        AsyncEventBus(callback_timeout=0.0)
    with pytest.raises(DomainValidationError):
        AsyncEventBus(dedup_max_size=0)
