"""Driving (inbound / primary) port contract for the Asynchronous Content-Based Event Bus."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ed_event_client.core.domain.subscription import (
    EventCallback,
    EventDecorator,
    EventPredicate,
    SubscriptionHandle,
    T,
)
from ed_event_client.core.ports.base import DrivingPort


@runtime_checkable
class EventBusPort(DrivingPort, Protocol):
    """Primary port exposing declarative, dynamic, and one-shot Event Bus patterns."""

    @property
    def is_closed(self) -> bool:
        """True if close() has been called on the Event Bus."""
        ...

    def on(
        self,
        event_type: type[T],
        *,
        predicate: EventPredicate[T] | None = None,
    ) -> EventDecorator[T]:
        """Decorator registering an async callback and returning it unmodified."""
        ...

    def subscribe(
        self,
        event_type: type[T],
        callback: EventCallback[T],
        *,
        predicate: EventPredicate[T] | None = None,
    ) -> SubscriptionHandle:
        """Register an async callback and return an idempotent SubscriptionHandle."""
        ...

    async def wait_for(
        self,
        event_type: type[T],
        *,
        predicate: EventPredicate[T] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109
    ) -> T:
        """Await a single matching event or raise TimeoutError if timeout expires."""
        ...

    async def publish(
        self,
        event: object,
        *,
        dedup_key: str | None = None,
    ) -> int:
        """Dispatch event to all matching waiters and subscribers, returning dispatch count."""
        ...

    async def drain(self, *, timeout: float | None = None) -> None:  # noqa: ASYNC109
        """Await tracked background callback tasks, cancelling stragglers on timeout."""
        ...

    async def close(self, *, drain_timeout: float | None = 5.0) -> None:
        """Close the bus, cancel pending waiters, drain active tasks, and clear registries."""
        ...
