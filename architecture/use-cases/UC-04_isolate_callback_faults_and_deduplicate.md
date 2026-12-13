---
title: "Use-Case Specification: UC-04 Deduplicate Replays and Isolate Callback Faults"
use_case_id: "UC-04"
status: "draft"
version: "1.0.0"
level: "sea_level"
primary_actor: "Event Bus Runtime (ed-event-client)"
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Use-Case Specification: UC-04 Deduplicate Replays and Isolate Callback Faults

## 1. Brief Description

As hydrated events arrive from the driven ingestion stream, the Event Bus suppresses duplicate deliveries using a bounded Idempotent Receiver cache and dispatches surviving events via Fire-and-Forget `asyncio.create_task()` with strong task tracking so slow or crashing callbacks never stall the stream or break sibling subscribers.

---

## 2. Actors

- **Primary Actor:** Event Bus Runtime (`ed-event-client`).
- **Supporting Actors:** Driven Ingestion Stream (`EventIngestionPort`), Registered Callbacks (**Your App**), Module Logger.

---

## 3. Pre-conditions

1. The Event Bus is consuming events from `EventIngestionPort` with a bounded deduplication cache (`max_size > 0`).
2. One or more subscribers are registered.

---

## 4. Basic Flow (Main Success Scenario)

1. A typed event arrives from `EventIngestionPort`.
2. The Idempotent Receiver computes the event's deduplication key and checks its bounded LRU cache (`RISK-04`).
3. Because the key is unseen, the cache records it (evicting the oldest entry if full) and passes the event to the Event Bus.
4. For each matching subscriber, the Event Bus schedules async callbacks via `asyncio.create_task()`, stores the task in a strong reference set (`RISK-01`), and attaches a done-callback that removes the task upon completion.
5. The ingestion loop immediately returns to await the next event without waiting for callbacks to finish.

---

## 5. Alternative Flows (Extensions)

- **2a. Duplicate Event Key Detected (Reconnect Replay):**
  1. The deduplication key is already present in the bounded cache.
  2. The event is dropped immediately; zero callbacks are invoked.
- **4a. Callback Raises an Unhandled Exception (`RISK-01`):**
  1. A scheduled callback raises an exception during execution.
  2. The done-callback catches the exception, logs it via `logging.getLogger(__name__)`, and removes the task from the tracking set.
  3. All other subscribers and the ingestion loop continue operating unaffected.

---

## 6. Post-conditions

- **Success Guarantee:** Side-effecting callbacks fire at most once per unique event within the deduplication window, and callback failures never terminate the ingestion loop.
- **Minimal Guarantee:** Deduplication memory remains strictly bounded (`O(max_size)`) and background tasks are never lost to garbage collection.
