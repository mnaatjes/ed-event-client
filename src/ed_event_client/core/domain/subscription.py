"""Pure domain models, type aliases, and registration validators for Event Bus subscriptions."""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from types import TracebackType
from typing import Any, TypeVar

from ed_event_client.core.domain.exceptions import (
    DomainValidationError,
    InvalidSubscriptionError,
)

T = TypeVar("T")
EventCallback = Callable[[T], Awaitable[None]]
EventPredicate = Callable[[T], bool]
EventDecorator = Callable[[EventCallback[T]], EventCallback[T]]
EventStreamIterator = AsyncIterator[tuple[object, str | None]]


def _is_async_callable(obj: object) -> bool:
    """Return True if obj is a coroutine function or callable object with async __call__."""
    if inspect.iscoroutinefunction(obj):
        return True
    if callable(obj):
        return inspect.iscoroutinefunction(obj.__call__)
    return False


def validate_registration(
    event_type: object,
    callback: object | None = None,
    predicate: object | None = None,
) -> None:
    """Validate Event Bus registration inputs fail-fast.

    Raises:
        InvalidSubscriptionError: If event_type is not a class, callback is not async,
            or predicate is not a synchronous callable.
    """
    if not isinstance(event_type, type):
        raise InvalidSubscriptionError(
            f"event_type must be a class/type, got {type(event_type).__name__}"
        )

    if callback is not None and not _is_async_callable(callback):
        raise InvalidSubscriptionError("callback must be an async coroutine function (async def)")

    if predicate is not None:
        if not callable(predicate):
            raise InvalidSubscriptionError(
                f"predicate must be a synchronous callable, got {type(predicate).__name__}"
            )
        if _is_async_callable(predicate):
            raise InvalidSubscriptionError(
                "predicate must be synchronous (def or lambda), not an async coroutine function"
            )


@dataclass(frozen=True)
class SubscriberSpec:
    """Immutable specification of a registered persistent Event Bus subscriber."""

    subscription_id: str
    event_type: type[Any]
    callback: Callable[[Any], Awaitable[None]]
    predicate: Callable[[Any], bool] | None = None

    def __post_init__(self) -> None:
        if not self.subscription_id or not self.subscription_id.strip():
            raise DomainValidationError("subscription_id cannot be empty")
        validate_registration(self.event_type, callback=self.callback, predicate=self.predicate)


@dataclass(frozen=True)
class WaiterSpec:
    """Immutable specification of a one-shot Future waiter."""

    waiter_id: str
    event_type: type[Any]
    future: asyncio.Future[Any]
    predicate: Callable[[Any], bool] | None = None

    def __post_init__(self) -> None:
        if not self.waiter_id or not self.waiter_id.strip():
            raise DomainValidationError("waiter_id cannot be empty")
        validate_registration(self.event_type, callback=None, predicate=self.predicate)


@dataclass
class SubscriptionHandle:
    """Idempotent revocation handle returned by EventBusPort.subscribe()."""

    subscription_id: str
    _unsubscribe_fn: Callable[[str], None] = field(repr=False)
    _active: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        if not self.subscription_id or not self.subscription_id.strip():
            raise DomainValidationError("subscription_id cannot be empty")

    @property
    def is_active(self) -> bool:
        """True if this handle has not yet been unsubscribed."""
        return self._active

    def unsubscribe(self) -> None:
        """Detach the subscriber from the Event Bus. Safe to call multiple times."""
        if not self._active:
            return
        self._active = False
        self._unsubscribe_fn(self.subscription_id)

    def __enter__(self) -> SubscriptionHandle:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.unsubscribe()

    async def __aenter__(self) -> SubscriptionHandle:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.unsubscribe()
