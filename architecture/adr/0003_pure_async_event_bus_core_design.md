---
title: "ADR-0003: Pure Asynchronous Event Bus Core Engine Design (Phase A)"
tags: ["architecture", "adr", "madr", "event-bus", "asyncio", "hexagonal", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
status: "accepted"
---

# ADR-0003: Pure Asynchronous Event Bus Core Engine Design (Phase A)

- **Status:** `accepted`
- **Date:** 2026-12-13
- **Deciders:** Repository Owner (`mnaatjes`), Engineering Architecture Agent
- **Related Documents:**
  - `architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md`
  - `architecture/designs/0001_pure_async_event_bus_core.md`
  - `architecture/risk/risk-list.md` (`RISK-01`–`RISK-10`)
  - `architecture/use-cases/UC-01` through `UC-04`
  - `architecture/notes/event_bus_patterns_primer.md`

---

## 1. Context and Problem Statement

Before integrating Elite Dangerous dependencies (`ed-client-core`, `ed-models`), `ed-event-client` must establish its pure Hexagonal Core Event Bus engine implementing three consumer patterns: declarative decorators (`@on`), dynamic subscriptions (`subscribe`/`unsubscribe`), and one-shot coroutine awaiting (`wait_for`).

Implementing the core engine independently of external schemas proves Hexagonal isolation, eliminates wire-format coupling from `core/domain/` and `core/use_cases/`, and allows deterministic offline testing of all async concurrency invariants (`RISK-01` through `RISK-10`).

---

## 2. Decision Drivers

- **Strict Hexagonal Isolation (`.importlinter`):** `core/domain/` must have zero imports from `core/ports/`, `core/use_cases/`, `adapters/`, or third-party packages.
- **Zero Dangling Async Tasks (`RISK-01`, $RE=16$):** Every spawned callback task must be strongly referenced until completion.
- **Non-Blocking Event Loop & Fault Isolation (`RISK-02`, `RISK-03`):** Synchronous predicates only; callback or predicate exceptions must never abort sibling fan-out.
- **Safe Concurrent Mutation & Zero Leaked Futures (`RISK-04`, `RISK-07`):** Unsubscribing during dispatch and cancelling/timing out `wait_for` must leave zero corrupted iterators or orphaned futures.
- **Bounded Memory Deduplication (`RISK-05`):** Duplicate event suppression must operate in O(1) time with a hard memory ceiling.

---

## 3. Considered Options

### Option 1: Build Pure Generic Core Engine First (Phase A) Using `isinstance` MRO Matching, `OrderedDict` LRU Deduplicator, and `AsyncEventBus` Use Case (Recommended)

- Split pure data models/validators/deduplicator into `core/domain/`, contract into `core/ports/driving/event_bus_port.py`, and async orchestration into `core/use_cases/event_bus.py`.
- Match subscribers via Python's native `isinstance(event, target_type)` so wildcard base classes work automatically without string topic registries.
- Return idempotent `SubscriptionHandle` (with sync/async context manager support) from `subscribe()`.

### Option 2: Couple Event Bus Directly to `ed-models` Base Classes in Phase A

- **Rejected:** Violates Hexagonal `core_domain_isolation`, forces `ed-models` into `core/domain/`, and conflates core async concurrency testing with external telemetry schema changes.

### Option 3: String-Based Event Topic Routing (e.g., `"FSDJump"`, `"*"`)

- **Rejected:** Breaks PEP 484 static generic type inference (`TypeVar("T")`), loses IDE autocompletion, and violates `RFC-0001` typed Pub/Sub guarantees (`RISK-06`).

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Pure Generic Core Engine (Phase A)**, implemented strictly per `architecture/designs/0001_pure_async_event_bus_core.md`.

### Key Architectural Invariants Adopted

1. **Pure Domain Split & Exception Hierarchy:** `core/domain/exceptions.py` defines `EventBusError`, `EventBusClosedError`, and `InvalidSubscriptionError(EventBusError, TypeError)`. `core/domain/subscription.py` and `core/domain/deduplicator.py` contain zero `ports` or `use_cases` imports.
2. **Driving Port Contract:** `core/ports/driving/event_bus_port.py` defines `EventBusPort(DrivingPort)` exposing `on`, `subscribe`, `wait_for`, `publish`, `drain`, and `close`.
3. **Fail-Fast Registration & Closed-Bus Guard:** Invalid registrations raise `InvalidSubscriptionError` (subclass of `TypeError`); calling `subscribe()`, `wait_for()`, or `publish()` after `close()` raises `EventBusClosedError`.
4. **Snapshot Fan-Out, Strong Task Set & Resource Bounds:** `AsyncEventBus.publish()` snapshots subscriber/waiter collections into tuples before iteration, enforces `max_concurrent_tasks` (default `1_024`, shedding excess tasks with `WARNING`), tracks every spawned `asyncio.Task` in `self._background_tasks`, and applies optional `callback_timeout` inside `_run_isolated()` to cancel stuck callbacks.
5. **Guaranteed Waiter Cleanup & Structured Library Logging:** `wait_for()` evicts waiters in `finally:`; `drain(timeout=...)` force-cancels stragglers on expiry; logging strictly obeys `NullHandler` (`DEBUG` lifecycle, `WARNING` timeouts/shedding/drain expiry, `ERROR` isolated callback/predicate exceptions, zero per-event `INFO` spam).

### Consequences

#### Positive Consequences
- **100% Schema-Independent Core:** Phase B (`ed-client-core` + `ed-models` integration) plugs into `EventBusPort` without modifying `AsyncEventBus`.
- **Bounded Resource Safety:** Stuck callbacks (`callback_timeout`) and slow consumers under burst load (`max_concurrent_tasks`) cannot silently exhaust event-loop tasks or RAM.
- **Deterministic Offline Verification:** All 3 patterns, failure modes, logging levels, and concurrency risks (`RISK-01`–`RISK-10`) are provable in milliseconds with synthetic dataclasses under the offline socket guard.

#### Negative Consequences
- **Linear Dispatch Scan:** `isinstance` matching iterates over registered subscribers per `publish()` call (`O(S)`). For an in-process client library with tens to hundreds of subscribers, this is negligible (microseconds) and far simpler than maintaining an MRO-invalidating type cache.

---

## 5. Validation & Touchpoints (Upon Approval)

1. `src/ed_event_client/core/domain/exceptions.py` — Add `EventBusError`, `EventBusClosedError`, and `InvalidSubscriptionError(EventBusError, TypeError)`.
2. `src/ed_event_client/core/domain/subscription.py` — Implement `SubscriberSpec`, `WaiterSpec`, `SubscriptionHandle`, and `validate_registration`.
3. `src/ed_event_client/core/domain/deduplicator.py` — Implement `BoundedDeduplicator`.
4. `src/ed_event_client/core/ports/driving/event_bus_port.py` — Implement `EventBusPort(DrivingPort)`.
5. `src/ed_event_client/core/use_cases/event_bus.py` — Implement `AsyncEventBus` (with `callback_timeout`, `max_concurrent_tasks`, closed-bus guard, structured logging) + offline unit test suite under `tests/unit/`.
