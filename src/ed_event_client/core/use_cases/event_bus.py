"""Pure asynchronous, typed, content-based Publish-Subscribe Event Bus engine."""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import Callable
from typing import Any

from ed_event_client.core.domain.deduplicator import BoundedDeduplicator
from ed_event_client.core.domain.exceptions import DomainValidationError, EventBusClosedError
from ed_event_client.core.domain.subscription import (
    EventCallback,
    EventPredicate,
    SubscriberSpec,
    SubscriptionHandle,
    T,
    WaiterSpec,
    validate_registration,
)
from ed_event_client.core.ports.driving.event_bus_port import EventBusPort

logger = logging.getLogger(__name__)


class ProcessEventBusUseCase(EventBusPort):
    """In-process reactive Event Bus supporting @on, subscribe/unsubscribe, and wait_for."""

    def __init__(
        self,
        *,
        dedup_max_size: int = 10_000,
        max_concurrent_tasks: int = 1_024,
        callback_timeout: float | None = None,
    ) -> None:
        if max_concurrent_tasks < 1:
            raise DomainValidationError(
                f"max_concurrent_tasks must be >= 1, got {max_concurrent_tasks}"
            )
        if callback_timeout is not None and callback_timeout <= 0:
            raise DomainValidationError(
                f"callback_timeout must be > 0 when set, got {callback_timeout}"
            )

        self._deduplicator = BoundedDeduplicator(max_size=dedup_max_size)
        self._max_concurrent_tasks = max_concurrent_tasks
        self._callback_timeout = callback_timeout
        self._subscribers: dict[str, SubscriberSpec] = {}
        self._waiters: dict[str, WaiterSpec] = {}
        self._background_tasks: set[asyncio.Task[None]] = set()
        self._closed = False

    @property
    def is_closed(self) -> bool:
        """True if close() has been called on the Event Bus."""
        return self._closed

    def _ensure_open(self) -> None:
        if self._closed:
            raise EventBusClosedError("Event Bus is closed and no longer accepts operations")

    def on(
        self,
        event_type: type[T],
        *,
        predicate: EventPredicate[T] | None = None,
    ) -> Callable[[EventCallback[T]], EventCallback[T]]:
        """Decorator registering an async callback and returning it unmodified."""
        self._ensure_open()
        validate_registration(event_type, callback=None, predicate=predicate)

        def decorator(callback: EventCallback[T]) -> EventCallback[T]:
            self.subscribe(event_type, callback, predicate=predicate)
            return callback

        return decorator

    def subscribe(
        self,
        event_type: type[T],
        callback: EventCallback[T],
        *,
        predicate: EventPredicate[T] | None = None,
    ) -> SubscriptionHandle:
        """Register an async callback and return an idempotent SubscriptionHandle."""
        self._ensure_open()
        validate_registration(event_type, callback=callback, predicate=predicate)

        subscription_id = uuid.uuid4().hex
        spec = SubscriberSpec(
            subscription_id=subscription_id,
            event_type=event_type,
            callback=callback,
            predicate=predicate,
        )
        self._subscribers[subscription_id] = spec
        logger.debug(
            "Registered subscriber %s for %s",
            subscription_id,
            event_type.__name__,
        )
        return SubscriptionHandle(subscription_id, self._remove_subscriber)

    def _remove_subscriber(self, subscription_id: str) -> None:
        removed = self._subscribers.pop(subscription_id, None)
        if removed is not None:
            logger.debug(
                "Unsubscribed %s for %s",
                subscription_id,
                removed.event_type.__name__,
            )

    async def wait_for(
        self,
        event_type: type[T],
        *,
        predicate: EventPredicate[T] | None = None,
        timeout: float | None = None,  # noqa: ASYNC109
    ) -> T:
        """Await a single matching event or raise TimeoutError if timeout expires."""
        self._ensure_open()
        validate_registration(event_type, callback=None, predicate=predicate)
        if timeout is not None and timeout <= 0:
            raise ValueError(f"timeout must be > 0 when set, got {timeout}")

        loop = asyncio.get_running_loop()
        future: asyncio.Future[T] = loop.create_future()
        waiter_id = uuid.uuid4().hex
        self._waiters[waiter_id] = WaiterSpec(
            waiter_id=waiter_id,
            event_type=event_type,
            future=future,
            predicate=predicate,
        )
        logger.debug("Registered waiter %s for %s", waiter_id, event_type.__name__)

        try:
            return await asyncio.wait_for(future, timeout=timeout)
        finally:
            self._waiters.pop(waiter_id, None)
            logger.debug("Cleaned up waiter %s for %s", waiter_id, event_type.__name__)

    async def publish(
        self,
        event: object,
        *,
        dedup_key: str | None = None,
    ) -> int:
        """Dispatch event to all matching waiters and subscribers, returning dispatch count."""
        self._ensure_open()

        if dedup_key is not None and self._deduplicator.check_and_record(dedup_key):
            logger.debug(
                "Suppressed duplicate %s with dedup_key=%s",
                type(event).__name__,
                dedup_key,
            )
            return 0

        waiters_snapshot = tuple(self._waiters.values())
        subscribers_snapshot = tuple(self._subscribers.values())
        dispatched = 0

        for waiter in waiters_snapshot:
            if not isinstance(event, waiter.event_type):
                continue
            if not self._evaluate_predicate(
                waiter.predicate,
                event,
                owner_id=waiter.waiter_id,
                owner_kind="waiter",
            ):
                continue
            if not waiter.future.done():
                self._waiters.pop(waiter.waiter_id, None)
                waiter.future.set_result(event)
                dispatched += 1

        for sub in subscribers_snapshot:
            if not isinstance(event, sub.event_type):
                continue
            if not self._evaluate_predicate(
                sub.predicate,
                event,
                owner_id=sub.subscription_id,
                owner_kind="subscriber",
            ):
                continue
            if len(self._background_tasks) >= self._max_concurrent_tasks:
                logger.warning(
                    "Shedding dispatch for subscriber %s (%s): active tasks %d >= max %d",
                    sub.subscription_id,
                    type(event).__name__,
                    len(self._background_tasks),
                    self._max_concurrent_tasks,
                )
                continue

            task: asyncio.Task[None] = asyncio.create_task(self._run_isolated(sub, event))
            self._background_tasks.add(task)
            task.add_done_callback(self._background_tasks.discard)
            dispatched += 1

        logger.debug(
            "Published %s to %d listeners",
            type(event).__name__,
            dispatched,
        )
        return dispatched

    def _evaluate_predicate(
        self,
        predicate: Callable[[Any], bool] | None,
        event: object,
        *,
        owner_id: str,
        owner_kind: str,
    ) -> bool:
        if predicate is None:
            return True
        try:
            return bool(predicate(event))
        except Exception:
            logger.exception(
                "Predicate raised unhandled exception for %s %s on %s",
                owner_kind,
                owner_id,
                type(event).__name__,
            )
            return False

    async def _run_isolated(self, sub: SubscriberSpec, event: object) -> None:
        try:
            if self._callback_timeout is not None:
                await asyncio.wait_for(sub.callback(event), timeout=self._callback_timeout)
            else:
                await sub.callback(event)
        except TimeoutError:
            logger.warning(
                "Callback for subscriber %s on %s exceeded callback_timeout=%.3fs",
                sub.subscription_id,
                type(event).__name__,
                self._callback_timeout,
            )
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception(
                "Unhandled exception in callback for subscriber %s on %s",
                sub.subscription_id,
                type(event).__name__,
            )

    async def drain(self, *, timeout: float | None = None) -> None:  # noqa: ASYNC109
        """Await tracked background callback tasks, cancelling stragglers on timeout."""
        if not self._background_tasks:
            return
        tasks = list(self._background_tasks)
        _, pending = await asyncio.wait(tasks, timeout=timeout)
        if pending:
            logger.warning(
                "drain(timeout=%s) expired with %d pending callback tasks; cancelling stragglers",
                timeout,
                len(pending),
            )
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    async def close(self, *, drain_timeout: float | None = 5.0) -> None:
        """Close the bus, cancel pending waiters, drain active tasks, and clear registries."""
        if self._closed:
            return
        self._closed = True

        waiters = list(self._waiters.values())
        self._waiters.clear()
        for waiter in waiters:
            if not waiter.future.done():
                waiter.future.cancel()

        self._subscribers.clear()
        await self.drain(timeout=drain_timeout)
        self._deduplicator.clear()


AsyncEventBus = ProcessEventBusUseCase
