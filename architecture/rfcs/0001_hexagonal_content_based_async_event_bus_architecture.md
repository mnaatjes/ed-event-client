---
title: "RFC-0001: Hexagonal Asynchronous, Typed, Content-Based Publish-Subscribe Event Bus Architecture"
rfc_id: "RFC-0001"
status: "draft"
authors: ["@mnaatjes"]
tags: ["architecture", "rfc", "hexagonal", "event-bus", "pub-sub", "content-based-router", "idempotent-receiver", "async"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# RFC-0001: Hexagonal Asynchronous, Typed, Content-Based Publish-Subscribe Event Bus Architecture

## 1. Summary & Context

Independent of any specific game or domain schema, `ed-event-client` implements an **Asynchronous, Typed, Content-Based Publish-Subscribe (Pub/Sub) Event Bus** (also known as an **In-Process Reactive Event Broker**) wrapped in **Hexagonal Architecture (Ports & Adapters)**.

Its sole mission is **Push-based reactive event delivery**: accepting an asynchronous stream of typed event objects, filtering out duplicate deliveries across transport reconnects (**Idempotent Receiver**), matching incoming events against registered subscribers by Python class hierarchy (`isinstance`) and optional stateless content predicates (**Content-Based Router**), and invoking subscriber callbacks concurrently without retaining domain state.

---

## 2. Core Architectural Components & Invariants

### 2.1 Hexagonal Directory Topology

```text
ed-event-client/
├── pyproject.toml
├── README.md
├── CHANGELOG.md
├── architecture/
├── src/
│   └── ed_event_client/
│       ├── __init__.py                   # Curated Top-Level Facade (__all__, NullHandler)
│       ├── py.typed                      # PEP 561 marker
│       ├── core/                         # Zero external infrastructure dependencies
│       │   ├── domain/
│       │   │   ├── bus.py                # Typed Content-Based Async Event Bus
│       │   │   ├── dedup.py              # Sliding-window Idempotent Receiver
│       │   │   └── models.py             # Subscription token, DispatchStats, Callback types
│       │   └── ports/
│       │       ├── driving/
│       │       │   └── event_bus_port.py # Public @on, subscribe, unsubscribe, wait_for contract
│       │       └── driven/
│       │           └── ingestion_port.py # AsyncIterator[Any] event source contract
│       ├── adapters/
│       │   ├── driving/
│       │   │   └── client.py             # EventClient driving facade
│       │   └── driven/
│       │       └── stream_adapter.py     # Thin driven adapter wrapping upstream stream source
│       └── bootstrap/
│           └── container.py              # Composition root wiring adapters & core bus
└── tests/
    ├── architecture/                     # Hexagonal boundary & facade enforcement
    └── unit/                             # 100% offline async unit tests
```

### 2.2 Subscription & Delivery Contract Invariants

1. **Class-Based Routing Only (Zero Magic Strings):** All subscriptions bind 1:1 to Python event classes (`type[T]`), matched via `isinstance(event, target_type)`. Raw string topic names are forbidden to preserve static type checking and IDE autocomplete.
2. **Zero Property-Diff State:** The Event Bus never stores prior event values or computes property-change diffs. Detecting state changes belongs exclusively to a separate stateful store.
3. **Synchronous Stateless Predicates (`predicate: Callable[[T], bool] | None`):**
   - Optional filter gates inspect *only* the arriving event instance and return `bool` synchronously before callback scheduling.
   - If a predicate raises an exception, the Event Bus catches and logs it, treats the match as `False`, and preserves stream liveness.
4. **Three Canonical Consumption Patterns:**
   - **Decorator (`@client.on(EventType, *, predicate=None)`):** Registers a sync or `async` callable taking 1 argument (`T`) and returns the original callable **unchanged** (enabling decorator stacking and direct unit testing).
   - **Dynamic Subscription (`sub = client.subscribe(EventType, callback, *, predicate=None)`):** Returns an immutable `Subscription` token supporting **idempotent** `sub.unsubscribe()` (calling twice never raises; prevents future invocations while letting in-flight tasks finish cleanly).
   - **One-Shot Awaiter (`await client.wait_for(EventType, *, predicate=None, timeout=None) -> T`):** Resolves an `asyncio.Future` on the first matching post-deduplication event, returns `T`, and removes its temporary subscription in a `finally:` block across success, `TimeoutError`, and `asyncio.CancelledError`.
5. **Fire-and-Forget Fault Isolation:** Async callbacks are scheduled via `asyncio.create_task()` with strong task-set references (preventing Python garbage-collection drops) and done-callback exception logging. A slow or crashing callback never blocks the ingestion loop or other subscribers.
6. **Idempotent Receiver (Sliding-Window Deduplication):** A bounded LRU/ring cache suppresses duplicate event keys across reconnects before dispatch so side-effecting callbacks never fire twice for the same event.
7. **Library-Safe Logging (PEP 282 / Python Logging Best Practice):** Uses `logging.getLogger(__name__)` and attaches only `logging.NullHandler()` at package root—never mutates the application's root logger or prints to stdout.

---

## 3. Objective Trade-Off Matrix

| Decision Driver | Option A: Hexagonal Content-Based Async Event Bus *(Proposed)* | Option B: Flat String-Keyed `EventEmitter` | Option C: Combined State + Event Monolith |
| :--- | :--- | :--- | :--- |
| **Static Type Safety** | **High** — `TypeVar` generic binding (`@on(T)`, `wait_for(T) -> T`). | **Low** — String topic typos fail silently at runtime. | **Medium** — Conflicting mental models. |
| **Testability & Isolation** | **High** — Core Event Bus + Deduplicator have zero transport dependencies. | **Medium** — Often coupled to I/O loop. | **Low** — State & event lifecycles entangled. |
| **Reconnect Resilience** | **High** — Bounded Idempotent Receiver prevents duplicate alerts. | **Low** — Replays trigger duplicate side effects. | **Medium** — Mixed idempotency semantics. |
| **Cognitive Clarity** | **High** — Pure Push/Doorbell mental model; zero state. | **Medium** — Lacks typed contracts and deduplication. | **Low** — Conflates Push and Pull. |

---

## 4. Governing Python Enhancement Proposals (PEPs)

| PEP | Title | Application to `ed-event-client` |
| :--- | :--- | :--- |
| **PEP 484 / PEP 695** | *Type Hints & Type Parameter Syntax* | Generic `TypeVar` signatures (`def wait_for[T](event_type: type[T], ...) -> T`) preserve exact event types through decorators, `subscribe`, and `wait_for`. |
| **PEP 508 / 517 / 518 / 621** | *Modern Packaging & Direct Dependencies* | Standard `pyproject.toml` (`hatchling`), strict direct PEP 508 dependency declarations, zero hidden transitive dependencies. |
| **PEP 525** | *Asynchronous Generators* | Driven `EventIngestionPort` consumes any `AsyncIterator` stream with native pull-paced backpressure. |
| **PEP 544** | *Protocols (Structural Subtyping)* | Lightweight port contracts and offline fake injection in unit tests. |
| **PEP 561** | *Distributing Type Information* | Ships `src/ed_event_client/py.typed` for downstream `mypy --strict` consumers. |
| **PEP 8** | *Style Guide (`__all__` & Imports)* | Explicit Top-Level Facade `__all__` exports with zero import-time side effects. |

---

## 5. Lifecycle & Next Steps

1. Review RFC-0001, `architecture/risk/risk-list.md` (`RISK-01`–`RISK-10`), and `architecture/use-cases/UC-01`–`UC-04`.
2. Promote RFC-0001 to **ADR-0001** specifying `pyproject.toml`, Hexagonal `import-linter` contracts, `scripts/verify.py`, and CI/CD.
3. Draft domain integration RFC-0002 binding `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) into the driven adapter.
