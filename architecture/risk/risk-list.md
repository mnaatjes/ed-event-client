---
title: "Master Risk Register: Hexagonal Content-Based Async Event Bus"
tags: ["architecture", "risk", "boehm", "inception", "event-bus", "async", "pub-sub"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Master Risk Register: Hexagonal Content-Based Async Event Bus

Governed by Barry Boehm's Software Risk Taxonomy ($RE = P \times I$, where Probability $P \in [1, 5]$ and Impact $I \in [1, 5]$).

> **Scope:** This Inception register tracks **strictly non-business-logic architectural risks** inherent to an Asynchronous, Typed, Content-Based Pub/Sub Event Bus built on Hexagonal Architecture. Domain-specific risks will be added separately during Elaboration.

- **Critical ($RE \ge 16$):** Architectural blocker; requires mitigation spike prior to construction.
- **Moderate ($9 \le RE \le 15$):** Actively monitored; mitigation planned in Elaboration.
- **Low ($RE < 9$):** Managed via standard engineering checks.

---

## Active Risk Ledger (Ranked by Risk Exposure)

| Risk ID | Risk Description | $P$ | $I$ | $RE$ | Priority | Status | Mitigation Strategy |
| :--- | :--- | :---: | :---: | :---: | :--- | :--- | :--- |
| **RISK-01** | **Silent Fire-and-Forget Task GC / Swallowed Exceptions:** Background `asyncio.create_task()` callbacks without strong references are garbage-collected mid-flight, or raise unhandled exceptions that go silently unlogged. | 4 | 4 | **16** | Critical | `active` | Track active tasks in a `set[asyncio.Task[Any]]` with `task.add_done_callback(...)` that discards completed tasks and logs unhandled exceptions via module logger. |
| **RISK-02** | **Slow or Blocking Callback Stalls Stream Ingestion:** A synchronous blocking callback (disk I/O, `time.sleep`) executed directly on the event loop freezes stream consumption for all other subscribers. | 3 | 4 | **12** | Moderate | `active` | Isolate async callbacks via `create_task()`, document non-blocking sync callback contract, and optionally offload slow sync callbacks via `loop.run_in_executor`. |
| **RISK-03** | **Memory Leak from Uncleaned `wait_for` Futures:** Cancelled or timed-out `wait_for()` callers leave orphaned temporary subscribers registered in the Event Bus registry. | 3 | 4 | **12** | Moderate | `active` | Always remove temporary `wait_for` subscriptions inside a `try ... finally:` block covering resolution, `TimeoutError`, and `asyncio.CancelledError`. |
| **RISK-04** | **Unbounded Deduplication Cache Growth:** A naive `set` tracking seen event keys grows indefinitely over multi-hour sessions, causing OOM. | 3 | 4 | **12** | Moderate | `active` | Implement the Idempotent Receiver as a strictly bounded LRU/FIFO `OrderedDict` (fixed `max_size` and optional TTL eviction). |
| **RISK-05** | **Predicate Exception Crashes Event Bus Loop:** A user-supplied `predicate=lambda e: ...` raises `AttributeError` or `KeyError` during dispatch, aborting delivery to all subsequent subscribers. | 3 | 3 | **9** | Moderate | `active` | Wrap every predicate evaluation in `try ... except Exception:`, log the failure, and evaluate as `False` without interrupting other subscribers. |
| **RISK-06** | **Registry Mutation During Iteration:** A callback calls `subscribe()` or `unsubscribe()` while the Event Bus is iterating over registered subscribers, raising `RuntimeError: Set changed size during iteration`. | 3 | 3 | **9** | Moderate | `active` | Iterate over a shallow snapshot (`tuple(subscribers)`) during every dispatch cycle. |
| **RISK-07** | **Hexagonal Boundary Violation (Core Imports Infrastructure):** `core/` accidentally imports HTTP/SSE transport libraries or driving adapters, breaking offline testability and hexagonal isolation. | 2 | 4 | **8** | Low | `active` | Enforce `import-linter` contracts (`core_domain_isolation`, `inward_dependency_direction`) in `scripts/verify.py` and CI. |
| **RISK-08** | **State Creep into Event Bus:** Developers add snapshot caches or property-change diffing to the Event Bus, violating the stateless Push paradigm. | 2 | 4 | **8** | Low | `active` | Enforce zero-state invariant in RFC-0001 / ADR-0001 and reject stateful reducer/snapshot symbols in PR reviews. |
| **RISK-09** | **Non-Idempotent Unsubscribe Errors:** Calling `sub.unsubscribe()` twice raises `KeyError`, complicating caller teardown logic. | 2 | 3 | **6** | Low | `active` | Use `dict.pop(sub_id, None)` / `set.discard(...)` so `unsubscribe()` is strictly idempotent. |
| **RISK-10** | **Root Logger Pollution:** Library calls `logging.basicConfig()` or attaches `StreamHandler` at import time, corrupting host application logging. | 2 | 3 | **6** | Low | `active` | Attach strictly `logging.NullHandler()` at package root and verify zero import-time side effects in automated tests. |
