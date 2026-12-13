---
title: "SDD-0001: Pure Asynchronous Content-Based Event Bus Core"
tags: ["architecture", "design", "sdd", "event-bus", "asyncio", "hexagonal", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
status: "accepted"
---

# SDD-0001: Pure Asynchronous Content-Based Event Bus Core

## 1. Context & Scope

This Software Design Document (SDD) specifies **Phase A** of `ed-event-client`: the **business-logic-independent** Asynchronous, Typed, Content-Based Publish-Subscribe (Pub/Sub) Event Bus inside the Hexagonal Core (`src/ed_event_client/core/`).

### 1.1 In Scope (Phase A)

- Pure domain value objects, exceptions, subscription models, and bounded deduplicator (`src/ed_event_client/core/domain/`).
- Driving Port protocol defining the canonical Event Bus contract (`src/ed_event_client/core/ports/driving/`).
- Application use-case engine implementing all three subscription patterns (`on`, `subscribe`/`unsubscribe`, `wait_for`), bounded task tracking, fault isolation, and graceful shutdown (`src/ed_event_client/core/use_cases/`).
- Comprehensive 100% offline unit test suite (`tests/unit/`) using synthetic domain dataclasses (`DummyEvent`, `SubEvent`).

### 1.2 Out of Scope (Deferred to Phase B)

- External dependencies (`ed-client-core`, `ed-models`, `ed-transport`).
- Ingestion Driven Adapters (`src/ed_event_client/adapters/driven/`).
- Top-level `EliteEventClient` Driving Facade and Composition Root wiring (`src/ed_event_client/adapters/driving/`, `src/ed_event_client/bootstrap/`).

---

## 2. Hexagonal Module Topology

Every module strictly obeys `.importlinter` contracts (`core_domain_isolation`, `inward_dependency_direction`, `domain_port_isolation`, `use_case_transport_isolation`, `composition_root_isolation`).

```text
src/ed_event_client/
└── core/
    ├── domain/
    │   ├── exceptions.py          # Existing DomainValidationError + EventBusError hierarchy
    │   ├── subscription.py        # SubscriberSpec, WaiterSpec, SubscriptionHandle, type aliases
    │   └── deduplicator.py        # BoundedDeduplicator (O(1) OrderedDict LRU ring buffer)
    ├── ports/
    │   └── driving/
    │       └── event_bus_port.py  # EventBusPort(DrivingPort) protocol
    └── use_cases/
        └── event_bus.py           # AsyncEventBus implementing EventBusPort
```

### Dependency Direction Proof

1. `core.domain.subscription` and `core.domain.deduplicator` import **only** Python standard library (`asyncio`, `collections`, `collections.abc`, `dataclasses`, `inspect`, `typing`, `uuid`) and `core.domain.exceptions`.
2. `core.ports.driving.event_bus_port` imports **only** `core.ports.base.DrivingPort` and `core.domain.subscription`.
3. `core.use_cases.event_bus` imports **only** `core.domain.*`, `core.ports.driving.event_bus_port`, and Python standard library (`asyncio`, `logging`, `typing`).

---

## 3. Domain Model & Contract Specification

### 3.1 Canonical Type Aliases (`core/domain/subscription.py`)

```python
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")
EventCallback = Callable[[T], Awaitable[None]]
EventPredicate = Callable[[T], bool]
```

### 3.2 Domain Exception Hierarchy (`core/domain/exceptions.py`)

```python
class EventBusError(Exception):
    """Base exception for all Event Bus domain and lifecycle errors."""


class EventBusClosedError(EventBusError):
    """Raised when subscribe, wait_for, or publish is invoked after close()."""


class InvalidSubscriptionError(EventBusError, TypeError):
    """Raised when registering an invalid event type, sync callback, or async predicate."""
```

- `InvalidSubscriptionError` inherits from both `EventBusError` and `TypeError` so callers catching either type behave consistently.
- Standard Python `TimeoutError` and `asyncio.CancelledError` are **never wrapped** on `wait_for()`.

### 3.3 Validation Rules (Fail-Fast at Registration)

A pure helper `validate_registration(event_type, callback, predicate)` enforces:

1. `isinstance(event_type, type)` must be `True`; otherwise raise `InvalidSubscriptionError`.
2. When `callback is not None`, `inspect.iscoroutinefunction(callback)` must be `True` (or callable object whose `__call__` is a coroutine function); otherwise raise `InvalidSubscriptionError`.
3. When `predicate is not None`, `callable(predicate)` must be `True` AND `not inspect.iscoroutinefunction(predicate)`; otherwise raise `InvalidSubscriptionError` (`RISK-02` prevention).

### 3.4 Domain Entities

1. **`SubscriberSpec` (frozen dataclass):**
   - `subscription_id: str` (unique token, e.g., `uuid4().hex`)
   - `event_type: type[Any]`
   - `callback: Callable[[Any], Awaitable[None]]`
   - `predicate: Callable[[Any], bool] | None = None`
2. **`WaiterSpec` (frozen dataclass):**
   - `waiter_id: str`
   - `event_type: type[Any]`
   - `future: asyncio.Future[Any]`
   - `predicate: Callable[[Any], bool] | None = None`
3. **`SubscriptionHandle` (class):**
   - Holds `subscription_id: str` and a private unsubscribe callable `_unsubscribe: Callable[[str], None]`.
   - `unsubscribe() -> None`: Idempotent; marks `_active = False` and invokes `_unsubscribe(self.subscription_id)`. Repeat calls are safe no-ops.
   - `is_active: bool` (read-only property).
   - Context manager support (`__enter__` returns `self`, `__exit__` calls `self.unsubscribe()`) and async context manager support (`__aenter__` returns `self`, `__aexit__` calls `self.unsubscribe()`).

### 3.5 Bounded Idempotent Deduplicator (`core/domain/deduplicator.py`)

- **`BoundedDeduplicator(max_size: int = 10_000)`:**
  - Validates `max_size >= 1`; otherwise raises `DomainValidationError`.
  - Backed by `collections.OrderedDict[str, None]`.
  - `check_and_record(key: str) -> bool`:
    - Returns `True` if `key` was **already seen** (moves `key` to most-recent end).
    - Returns `False` if `key` is **new** (inserts `key`; if `len > max_size`, evicts oldest via `popitem(last=False)`).
  - Guarantees **O(1)** amortized time complexity and strictly bounded memory (`RISK-05`).
  - `clear() -> None` and `__len__() -> int`.

---

## 4. Driving Port & Use-Case Engine Specification

### 4.1 `EventBusPort(DrivingPort)` (`core/ports/driving/event_bus_port.py`)

Exposes the exact contract consumed by Driving Adapters (and later `EliteEventClient`):

- `on(self, event_type: type[T], *, predicate: EventPredicate[T] | None = None) -> Callable[[EventCallback[T]], EventCallback[T]]`
- `subscribe(self, event_type: type[T], callback: EventCallback[T], *, predicate: EventPredicate[T] | None = None) -> SubscriptionHandle`
- `async def wait_for(self, event_type: type[T], *, predicate: EventPredicate[T] | None = None, timeout: float | None = None) -> T`
- `async def publish(self, event: object, *, dedup_key: str | None = None) -> int` (returns count of matched callbacks/waiters dispatched)
- `async def drain(self, *, timeout: float | None = None) -> None` (awaits all currently tracked background callback tasks; cancels stragglers on timeout)
- `async def close(self, *, drain_timeout: float | None = 5.0) -> None` (marks bus closed, cancels pending `wait_for` futures, drains/cancels active tasks, clears registries)

### 4.2 `AsyncEventBus` Configuration & Resource Bounds (`core/use_cases/event_bus.py`)

`AsyncEventBus.__init__` accepts strictly validated operational guardrails:

- `dedup_max_size: int = 10_000` (`>= 1`, validated by `BoundedDeduplicator`).
- `max_concurrent_tasks: int = 1_024` (`>= 1`; otherwise raises `DomainValidationError`). Hard ceiling on `len(self._background_tasks)` preventing memory exhaustion if Callbacks hang or lag behind high-frequency event bursts.
- `callback_timeout: float | None = None` (`None` or `> 0`; otherwise raises `DomainValidationError`). Optional per-invocation wall-clock timeout applied inside `_run_isolated()` via `asyncio.wait_for(...)` so a stuck Callback is cancelled and reclaimed automatically.

### 4.3 `AsyncEventBus` Engine Mechanics

#### A. Closed-Bus Guard
- `is_closed: bool` property reflects lifecycle state.
- Calling `subscribe()`, `wait_for()`, or `publish()` after `close()` raises `EventBusClosedError`.
- Calling `close()` more than once is idempotent (safe no-op).

#### B. Declarative Decorator (`on`)
- Validates `event_type` and `predicate` eagerly when `@bus.on(...)` is invoked.
- Inner decorator calls `self.subscribe(event_type, callback, predicate=predicate)` and returns `callback` **unmodified** (`UC-01`).

#### C. Dynamic Subscription (`subscribe` / `unsubscribe`)
- Checks `not self._closed`; validates inputs via `validate_registration`.
- Stores `SubscriberSpec` in `self._subscribers: dict[str, SubscriberSpec]`.
- Returns `SubscriptionHandle(subscription_id, self._remove_subscriber)`.
- `_remove_subscriber(subscription_id)` executes `self._subscribers.pop(subscription_id, None)` (idempotent, `UC-02`).

#### D. One-Shot Await (`wait_for`)
- Checks `not self._closed`; validates `event_type` and `predicate`.
- Validates `timeout is None or timeout > 0`; otherwise raises `ValueError`.
- Obtains running loop via `asyncio.get_running_loop()`, allocates `future: asyncio.Future[T] = loop.create_future()`, and inserts `WaiterSpec` into `self._waiters: dict[str, WaiterSpec]`.
- Awaits `asyncio.wait_for(future, timeout=timeout)` inside `try ... finally: self._waiters.pop(waiter_id, None)` (`UC-03`, `RISK-07`).

#### E. Content-Based Fan-Out, Backpressure & Fault Isolation (`publish`)
1. **Closed Guard:** If `self._closed`, raise `EventBusClosedError`.
2. **Deduplication Check (`RISK-05`):** If `dedup_key is not None` and `self._deduplicator.check_and_record(dedup_key)` is `True`, log at `DEBUG` and return `0`.
3. **Snapshot Capture (`RISK-04`):** Take frozen tuple snapshots of `tuple(self._subscribers.values())` and `tuple(self._waiters.values())` before iterating.
4. **One-Shot Waiter Resolution:** For each `waiter` in `waiters_snapshot`:
   - If `not isinstance(event, waiter.event_type)`: continue.
   - Evaluate `predicate` inside `try ... except Exception:` (log `ERROR` with `exc_info=True` and continue without failing other waiters, `RISK-03`).
   - If matched and `not waiter.future.done()`: remove `waiter.waiter_id` from `self._waiters`, call `waiter.future.set_result(event)`, increment dispatch count.
5. **Subscriber Fan-Out & Concurrency Cap (`RISK-01`, `RISK-03`):** For each `sub` in `subscribers_snapshot`:
   - If `not isinstance(event, sub.event_type)`: continue.
   - Evaluate `predicate` inside `try ... except Exception:` (log `ERROR` with `exc_info=True` and continue, `RISK-03`).
   - **Concurrency Cap Check:** If `len(self._background_tasks) >= self._max_concurrent_tasks`, log `WARNING` (shedding dispatch with subscriber ID, event type, and active task count) and `continue` without spawning an unbounded task.
   - Schedule `task = asyncio.create_task(self._run_isolated(sub, event))`, add `task` to `self._background_tasks: set[asyncio.Task[None]]`, attach `task.add_done_callback(self._background_tasks.discard)`, and increment dispatch count.
6. **`_run_isolated(sub, event)`:**
   - Executes `await asyncio.wait_for(sub.callback(event), timeout=self._callback_timeout)` when `callback_timeout is not None`, else `await sub.callback(event)`.
   - `except TimeoutError:` logs `WARNING` with subscriber ID, event type, and `callback_timeout` value (reclaiming stuck task).
   - `except asyncio.CancelledError:` re-raises cleanly for cooperative shutdown.
   - `except Exception:` logs `ERROR` via `logger.exception(...)`, guaranteeing callback exceptions never propagate to the event loop (`UC-04`, `RISK-03`).

#### F. Graceful Shutdown (`drain` & `close`)
- **`drain(timeout=None)`:** Snapshots `list(self._background_tasks)`. If non-empty, awaits `asyncio.wait(tasks, timeout=timeout)`. If any tasks remain pending after `timeout`, logs `WARNING` with pending count, cancels each straggler, and awaits `asyncio.gather(*pending, return_exceptions=True)`.
- **`close(drain_timeout=5.0)`:** Sets `self._closed = True`, cancels all pending `self._waiters` futures and clears `self._waiters`, clears `self._subscribers`, calls `await self.drain(timeout=drain_timeout)`, and clears `self._deduplicator`.

---

## 5. Structured Library Logging Contract (`RISK-10`)

`AsyncEventBus` uses module-scoped `logger = logging.getLogger(__name__)` propagating to the package root `ed_event_client` (which attaches only `logging.NullHandler()`). It **never** calls `logging.basicConfig()` or `print()`, and **never** logs per-event `INFO` spam.

| Condition | Level | Structured Context Included | Recovery Behavior |
| :--- | :--- | :--- | :--- |
| Subscriber registered / unsubscribed | `DEBUG` | `subscription_id`, `event_type.__name__` | Normal lifecycle |
| Waiter registered / resolved / cleaned up | `DEBUG` | `waiter_id`, `event_type.__name__` | Normal lifecycle |
| Event published / duplicate suppressed | `DEBUG` | `event_type.__name__`, `dispatched_count` or `dedup_key` | Normal dispatch or silent drop |
| Callback exceeded `callback_timeout` | `WARNING` | `subscription_id`, `event_type.__name__`, `callback_timeout` | Stuck task cancelled; bus continues |
| `max_concurrent_tasks` cap reached | `WARNING` | `subscription_id`, `event_type.__name__`, `active_tasks`, `max_concurrent_tasks` | New task shed; bus continues |
| `drain(timeout=...)` expired with stragglers | `WARNING` | `pending_count`, `timeout` | Remaining tasks force-cancelled |
| Unhandled exception in Callback or predicate | `ERROR` (`exc_info=True`) | `subscription_id`/`waiter_id`, `event_type.__name__`, traceback | Exception swallowed; sibling fan-out continues |

---

## 6. Offline Unit Test Plan (`tests/unit/`)

All tests execute under the autouse socket-blocking guard (`tests/unit/conftest.py`) with synthetic dataclasses (`BaseEvent`, `AlphaEvent(BaseEvent)`, `BetaEvent(BaseEvent)`):

1. **`test_deduplicator.py`:** First-seen vs duplicate detection, LRU eviction at `max_size`, `DomainValidationError` on `max_size < 1`, `clear()`.
2. **`test_event_bus_decorator.py` (`UC-01`):** Exact type match, base-class wildcard match, predicate filtering, original function returned unmodified, `InvalidSubscriptionError` (also `TypeError`) on sync callback or async predicate.
3. **`test_event_bus_dynamic.py` (`UC-02`, `RISK-04`):** `subscribe`/`unsubscribe` lifecycle, double-`unsubscribe` idempotency, `with` / `async with` context manager cleanup, self-unsubscribing *inside* an active callback during fan-out without `RuntimeError`.
4. **`test_event_bus_wait_for.py` (`UC-03`, `RISK-07`):** Resolves on first match, ignores non-matching type/predicate, raises `TimeoutError` and cleans up waiter registry, cleans up waiter registry on `asyncio.CancelledError`, resolves at most once under rapid publish bursts.
5. **`test_event_bus_fault_isolation.py` (`UC-04`, `RISK-01`, `RISK-03`, `RISK-05`):** Raising callback/predicate isolated and logged at `ERROR`, strong-reference `_background_tasks` set empties after `drain()`, `dedup_key` suppresses duplicates, stuck callback cancelled by `callback_timeout` and logged at `WARNING`, `max_concurrent_tasks` cap sheds excess tasks and logs `WARNING`, `drain(timeout=...)` cancels stragglers, and `close()` cancels waiters and causes subsequent calls to raise `EventBusClosedError`.
