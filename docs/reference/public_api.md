---
title: "Public API Reference"
tags: ["docs", "reference", "api", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Public API Reference

All supported public symbols are exported directly from the top-level package `ed_event_client`:

```python
from ed_event_client import (
    EliteEventClient,
    EventBusClosedError,
    EventBusError,
    InvalidSubscriptionError,
    StreamConfig,
    SubscriptionHandle,
    __version__,
    create_event_client,
)
```

---

## 1. Factory Entry Point

### `create_event_client(...) -> EliteEventClient`

Recommended constructor for applications. Wires the internal Event Bus and `ed-client-core` stream adapter into an `EliteEventClient`.

| Parameter | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `config` | `StreamConfig \| None` | `None` (`StreamConfig()`) | Connection and stream settings (`base_url`, `endpoint`, `topic`, `filter_historical`, `since_timestamp`, `api_key`). |
| `dedup_max_size` | `int` | `10_000` | Maximum SHA-256 deduplication keys retained in the O(1) LRU window (`>= 1`). |
| `max_concurrent_tasks` | `int` | `1_024` | Hard cap on concurrent in-flight callback tasks (`>= 1`). Excess dispatches are shed with a `WARNING` log. |
| `callback_timeout` | `float \| None` | `None` | Optional per-callback wall-clock timeout in seconds (`> 0` when set). Hung callbacks are cancelled with a `WARNING` log. |
| `raw_stream` | `RawFrameStreamProtocol \| None` | `None` | Optional injected frame stream for offline unit testing. |

---

## 2. `EliteEventClient`

Main driving facade managing typed `ed-models` subscriptions (`JournalEvent`, any `JournalEvent` subclass, or `StatusTelemetry`) and background stream lifecycle.

### Properties

- `is_running -> bool`: `True` while the background stream ingestion task is active.
- `is_closed -> bool`: `True` after `stop()` has closed the underlying Event Bus.

### Subscription Methods

- **`on(event_type: type[EventT], *, predicate: Callable[[EventT], bool] | None = None)`**
  - Decorator registering an `async def` callback and returning the original function unmodified.
  - Raises `InvalidSubscriptionError` if `event_type` is not a valid `ed-models` class, callback is not `async def`, or `predicate` is `async def`.
  - Raises `EventBusClosedError` if the client is already closed.
- **`subscribe(event_type: type[EventT], callback: Callable[[EventT], Awaitable[None]], *, predicate: Callable[[EventT], bool] | None = None) -> SubscriptionHandle`**
  - Registers an `async def` callback and returns an idempotent `SubscriptionHandle`.
  - Raises `InvalidSubscriptionError` or `EventBusClosedError`.
- **`async wait_for(event_type: type[EventT], *, predicate: Callable[[EventT], bool] | None = None, timeout: float | None = None) -> EventT`**
  - Awaits the first matching event and returns it.
  - Raises `TimeoutError` if `timeout` expires, `ValueError` if `timeout <= 0`, `InvalidSubscriptionError` on invalid arguments, or `EventBusClosedError` if closed.

### Lifecycle Methods

- **`async start() -> None`**: Starts background telemetry ingestion (idempotent).
- **`async drain(*, timeout: float | None = None) -> None`**: Awaits in-flight callback tasks; cancels stragglers with a `WARNING` log if `timeout` expires.
- **`async stop(*, drain_timeout: float | None = 5.0) -> None`**: Cancels background ingestion, cancels pending `wait_for` futures, drains/cancels active tasks, and closes the bus (idempotent).
- **`async aclose(*, drain_timeout: float | None = 5.0) -> None`**: Async context-manager-aligned alias for `stop()`.
- **`async with client:`**: Calls `await client.start()` on entry and `await client.stop()` on exit.

---

## 3. `SubscriptionHandle`

Returned by `client.subscribe(...)`.

- `subscription_id: str` — Unique identifier for the registration.
- `is_active: bool` — `True` until `unsubscribe()` is called.
- `unsubscribe() -> None` — Detaches the subscriber cleanly; idempotent (repeat calls are no-ops).
- Supports both `with handle:` and `async with handle:` automatic cleanup.

---

## 4. `StreamConfig` (Re-exported from `ed-client-core`)

Immutable configuration dataclass for the telemetry stream:

| Field | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `base_url` | `str` | `"http://localhost:8080"` | Base URL of the `ed-telemetry` server. |
| `endpoint` | `str` | `"/api/v1/stream"` | SSE stream endpoint path. |
| `topic` | `str \| None` | `None` | Optional server-side topic filter. |
| `filter_historical` | `bool` | `True` | Drop historical replay frames predating stream connection. |
| `since_timestamp` | `str \| None` | `None` | Optional ISO-8601 cursor override. |
| `api_key` | `str \| None` | `None` | Optional API key sent via `X-API-Key` default header. |

---

## 5. Exception Hierarchy

- `EventBusError`: Root exception for Event Bus domain and lifecycle errors.
- `EventBusClosedError(EventBusError)`: Raised when `on()`, `subscribe()`, or `wait_for()` is called after `stop()`.
- `InvalidSubscriptionError(EventBusError, TypeError)`: Raised fail-fast when passing a string, Enum, non-`ed-models` class, synchronous callback, or `async def` predicate.
