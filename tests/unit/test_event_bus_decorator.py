"""Offline unit tests for Pattern 1: Declarative Decorator @bus.on(...) (UC-01)."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from ed_event_client.core.domain.exceptions import InvalidSubscriptionError
from ed_event_client.core.use_cases.event_bus import AsyncEventBus


@dataclass(frozen=True)
class BaseEvent:
    tag: str


@dataclass(frozen=True)
class AlphaEvent(BaseEvent):
    value: int


@dataclass(frozen=True)
class BetaEvent(BaseEvent):
    label: str


@pytest.mark.asyncio
async def test_decorator_dispatches_exact_type_and_returns_original_function() -> None:
    bus = AsyncEventBus()
    received: list[AlphaEvent] = []

    @bus.on(AlphaEvent)
    async def on_alpha(event: AlphaEvent) -> None:
        received.append(event)

    assert on_alpha.__name__ == "on_alpha"
    await bus.publish(BetaEvent(tag="b", label="skip"))
    await bus.publish(AlphaEvent(tag="a", value=42))
    await bus.drain()

    assert received == [AlphaEvent(tag="a", value=42)]

    # Original function remains directly callable in unit tests
    await on_alpha(AlphaEvent(tag="direct", value=7))
    assert len(received) == 2


@pytest.mark.asyncio
async def test_decorator_supports_base_class_wildcard_and_predicate() -> None:
    bus = AsyncEventBus()
    wildcard_seen: list[BaseEvent] = []
    filtered_seen: list[AlphaEvent] = []

    @bus.on(BaseEvent)
    async def on_any(event: BaseEvent) -> None:
        wildcard_seen.append(event)

    @bus.on(AlphaEvent, predicate=lambda e: e.value > 10)
    async def on_large_alpha(event: AlphaEvent) -> None:
        filtered_seen.append(event)

    await bus.publish(AlphaEvent(tag="small", value=5))
    await bus.publish(AlphaEvent(tag="big", value=25))
    await bus.publish(BetaEvent(tag="beta", label="hi"))
    await bus.drain()

    assert len(wildcard_seen) == 3
    assert filtered_seen == [AlphaEvent(tag="big", value=25)]


def test_decorator_rejects_non_type_sync_callback_and_async_predicate() -> None:
    bus = AsyncEventBus()

    with pytest.raises(InvalidSubscriptionError) as exc_info:
        bus.on("not_a_type")  # type: ignore[arg-type]
    assert isinstance(exc_info.value, TypeError)

    async def bad_async_pred(event: AlphaEvent) -> bool:
        return event.value > 0

    with pytest.raises(InvalidSubscriptionError):
        bus.on(AlphaEvent, predicate=bad_async_pred)  # type: ignore[arg-type]

    def sync_callback(event: AlphaEvent) -> None:
        _ = event

    with pytest.raises(InvalidSubscriptionError):
        bus.on(AlphaEvent)(sync_callback)  # type: ignore[arg-type]
