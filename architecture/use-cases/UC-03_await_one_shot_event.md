---
title: "Use-Case Specification: UC-03 Await One-Shot Typed Event via wait_for"
use_case_id: "UC-03"
status: "draft"
version: "1.0.0"
level: "sea_level"
primary_actor: "Application Developer (Your App)"
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Use-Case Specification: UC-03 Await One-Shot Typed Event via `wait_for`

## 1. Brief Description

An application pauses a sequential `async` workflow via `event = await client.wait_for(EventType, predicate=..., timeout=...)` until a single matching event arrives, receiving the strongly-typed event instance with guaranteed automatic cleanup of the temporary subscription.

---

## 2. Actors

- **Primary Actor:** Application Developer (**Your App** procedural workflow).
- **Supporting Actors:** Event Bus (`ed-event-client`), `asyncio` Event Loop.

---

## 3. Pre-conditions

1. An Event Bus is running on the active `asyncio` event loop.

---

## 4. Basic Flow (Main Success Scenario)

1. **Your App** awaits `event = await client.wait_for(EventType, predicate=..., timeout=timeout_s)`.
2. The Event Bus creates an `asyncio.Future[T]` and registers a temporary one-shot subscriber for `EventType`.
3. The first post-deduplication event matching `isinstance(e, EventType)` and `predicate(e)` resolves the future with `e`.
4. The `finally:` block immediately removes the temporary subscriber from the registry (`RISK-03`).
5. `wait_for()` returns the strongly-typed instance `e` to **Your App**.

---

## 5. Alternative Flows (Extensions)

- **3a. Timeout Elapsed (`RISK-03`):**
  1. `timeout_s` expires before any matching event arrives.
  2. `asyncio.wait_for` raises `TimeoutError` (`asyncio.TimeoutError`).
  3. The `finally:` block removes the temporary subscriber cleanly (zero orphaned entries).
- **3b. Caller Cancels Awaiting Task (`RISK-03`):**
  1. The awaiting coroutine receives `asyncio.CancelledError`.
  2. The `finally:` block removes the temporary subscriber and re-raises `CancelledError`.

---

## 6. Post-conditions

- **Success Guarantee:** Exactly one matching typed event is returned and zero temporary subscriptions remain in memory.
- **Minimal Guarantee:** On timeout or cancellation, the temporary subscriber is always removed.
