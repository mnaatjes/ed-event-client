---
title: "Use-Case Specification: UC-01 Register Event Callback via Typed Decorator"
use_case_id: "UC-01"
status: "draft"
version: "1.0.0"
level: "sea_level"
primary_actor: "Application Developer (Your App)"
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Use-Case Specification: UC-01 Register Event Callback via Typed Decorator

## 1. Brief Description

An application developer decorates a synchronous or asynchronous Python function with `@client.on(EventType, predicate=...)` so the Event Bus invokes it whenever a matching typed event arrives, while preserving the original function unchanged for stacking and direct unit testing.

---

## 2. Actors

- **Primary Actor:** Application Developer (writing **Your App**).
- **Supporting Actors:** Event Bus (`ed-event-client`), Static Type Checker (`mypy --strict`).

---

## 3. Pre-conditions

1. An `EventClient` / Event Bus instance has been constructed.
2. The target `EventType` is a valid Python class (not a raw string).
3. The decorated callable accepts exactly 1 argument typed as `EventType` (`Callable[[T], None | Awaitable[None]]`).

---

## 4. Basic Flow (Main Success Scenario)

1. The Application Developer applies `@client.on(EventType)` (optionally with `predicate=lambda e: ...`) to a `def` or `async def` callback function.
2. The Event Bus registers the `(EventType, callback, predicate)` entry in its internal subscriber registry.
3. The decorator returns the original callable **unchanged**.
4. When an event `e` arrives such that `isinstance(e, EventType)` is `True` and `predicate(e)` (if supplied) returns `True`, the Event Bus schedules the callback without blocking the stream.

---

## 5. Alternative Flows (Extensions)

- **1a. Stacked Decorators on a Single Callback:**
  1. The developer stacks `@client.on(EventA)` and `@client.on(EventB)` on the same function.
  2. Because `@client.on` returns the original function unchanged, both registrations succeed cleanly.
- **4a. Predicate Returns `False` or Raises an Exception (`RISK-05`):**
  1. If `predicate(e)` returns `False`, the callback is not invoked.
  2. If `predicate(e)` raises an exception, the Event Bus catches and logs it, treats the match as `False`, and continues dispatching to other subscribers.

---

## 6. Post-conditions

- **Success Guarantee:** The callback is registered with full static type preservation and invoked on every matching post-deduplication event.
- **Minimal Guarantee:** The original decorated function remains directly callable in unit tests with zero wrapper mutation.
