"""Driving facade exposing typed ed-models subscriptions and managed stream lifecycle."""

from __future__ import annotations

import asyncio
import logging
from types import TracebackType
from typing import TypeVar

from ed_client_core import (
    FileDeltaEvent,
    GameProcessEvent,
    StreamConnectedEvent,
    TelemetryAuditEvent,
)
from ed_models import JournalEvent, StatusTelemetry

from ed_event_client.core.domain.exceptions import InvalidSubscriptionError
from ed_event_client.core.domain.subscription import (
    EventCallback,
    EventDecorator,
    EventPredicate,
    SubscriptionHandle,
)
from ed_event_client.core.ports.driven.telemetry_stream_port import TelemetryStreamPort
from ed_event_client.core.ports.driving.event_bus_port import EventBusPort

logger = logging.getLogger(__name__)

type TelemetryEvent = (
    JournalEvent
    | StatusTelemetry
    | StreamConnectedEvent
    | FileDeltaEvent
    | TelemetryAuditEvent
    | GameProcessEvent
)
EventT = TypeVar("EventT", bound=TelemetryEvent)


def _validate_telemetry_event_type(event_type: object) -> None:
    """Ensure event_type is a valid ed-models class or ed-client-core control DTO."""
    if not isinstance(event_type, type) or not issubclass(
        event_type,
        JournalEvent
        | StatusTelemetry
        | StreamConnectedEvent
        | FileDeltaEvent
        | TelemetryAuditEvent
        | GameProcessEvent,
    ):
        raise InvalidSubscriptionError(
            "event_type must be JournalEvent (or subclass), StatusTelemetry, "
            "StreamConnectedEvent, FileDeltaEvent, TelemetryAuditEvent, or GameProcessEvent; "
            f"got {event_type!r}"
        )


class EliteEventClient:
    """Async facade binding ed-models types 1:1 to EventBusPort and TelemetryStreamPort."""

    def __init__(
        self,
        *,
        event_bus: EventBusPort,
        telemetry_stream: TelemetryStreamPort,
    ) -> None:
        self._bus = event_bus
        self._stream = telemetry_stream
        self._ingest_task: asyncio.Task[None] | None = None

    @property
    def is_running(self) -> bool:
        """True if the background telemetry ingestion loop is currently active."""
        return self._ingest_task is not None and not self._ingest_task.done()

    @property
    def is_closed(self) -> bool:
        """True if the underlying Event Bus has been closed."""
        return self._bus.is_closed

    def on(
        self,
        event_type: type[EventT],
        *,
        predicate: EventPredicate[EventT] | None = None,
    ) -> EventDecorator[EventT]:
        """Decorator registering an async callback for a specific ed-models class."""
        _validate_telemetry_event_type(event_type)
        return self._bus.on(event_type, predicate=predicate)

    def subscribe(
        self,
        event_type: type[EventT],
        callback: EventCallback[EventT],
        *,
        predicate: EventPredicate[EventT] | None = None,
    ) -> SubscriptionHandle:
        """Register an async callback for an ed-models class and return a SubscriptionHandle."""
        _validate_telemetry_event_type(event_type)
        return self._bus.subscribe(event_type, callback, predicate=predicate)

    async def wait_for(
        self,
        event_type: type[EventT],
        *,
        predicate: EventPredicate[EventT] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109
    ) -> EventT:
        """Await a single matching ed-models event or raise TimeoutError on expiry."""
        _validate_telemetry_event_type(event_type)
        return await self._bus.wait_for(event_type, predicate=predicate, timeout=timeout)

    async def start(self) -> None:
        """Start background telemetry ingestion feeding live events into the Event Bus."""
        if self.is_running:
            return
        self._ingest_task = asyncio.create_task(self._consume_stream())

    async def _consume_stream(self) -> None:
        try:
            async for event, dedup_key in self._stream.stream_events():
                if self._bus.is_closed:
                    break
                await self._bus.publish(event, dedup_key=dedup_key)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Telemetry ingestion loop terminated with unhandled error")

    async def drain(self, *, timeout: float | None = None) -> None:  # noqa: ASYNC109
        """Await all currently tracked in-flight callback tasks on the Event Bus."""
        await self._bus.drain(timeout=timeout)

    async def stop(self, *, drain_timeout: float | None = 5.0) -> None:
        """Stop background ingestion, cancel pending waiters, and close the Event Bus."""
        if self._ingest_task is not None:
            if not self._ingest_task.done():
                self._ingest_task.cancel()
            try:
                await self._ingest_task
            except asyncio.CancelledError:
                pass
            self._ingest_task = None

        await self._bus.close(drain_timeout=drain_timeout)

    async def aclose(self, *, drain_timeout: float | None = 5.0) -> None:
        """Idempotent async close alias delegating to stop() (FAC-03)."""
        await self.stop(drain_timeout=drain_timeout)

    async def __aenter__(self) -> EliteEventClient:
        await self.start()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.stop()
