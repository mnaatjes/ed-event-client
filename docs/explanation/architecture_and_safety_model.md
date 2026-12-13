---
title: "Architecture & Safety Model"
tags: ["docs", "explanation", "architecture", "safety", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Architecture & Safety Model

This page explains **why** `ed-event-client` is designed the way it is—and how its internal safety nets protect long-running applications.

---

## 1. Stateless Push ("Doorbell") vs. Stateful Snapshots

`ed-event-client` is deliberately **stateless**. It notifies your code *when something happens* (`FSDJump`, `Docked`, `StatusTelemetry`), without trying to maintain a mutable snapshot of your ship or commander state.

- **Use `ed-event-client`** when you want to **react** to discrete events as they happen.
- **Keep state in your app (or `ed-state-client`)** when you want to **query** current commander/ship properties at any time.

---

## 2. Why Class-Based 1:1 Subscriptions (No Strings or Enums)

Every subscription method (`@client.on`, `client.subscribe`, `client.wait_for`) accepts an actual `ed-models` Python class—never a string like `"FSDJump"`.

- **Static Type Checking & Autocomplete:** Because the class type `type[EventT]` flows straight into your callback parameter, MyPy (`--strict`) and your IDE know every field on `event` automatically.
- **Zero Drift on `ed-models` Upgrades:** `ed-event-client` does not maintain a hardcoded list of event names. Whenever `ed-models` adds a new `JournalEvent` subclass, it works 1:1 immediately with zero code generation.
- **Automatic Wildcards:** Python's `isinstance()` matching means subscribing to `JournalEvent` automatically matches every journal event subclass.

---

## 3. How the Five Safety Nets Protect Your App

1. **Strong-Reference Task Tracking:** Every dispatched callback runs in its own `asyncio.Task` stored in an internal set until completion, preventing Python's garbage collector from silently dropping in-flight callbacks.
2. **Fault Isolation:** Unhandled exceptions in a callback or predicate are caught and logged at `ERROR`—a broken listener can never crash the stream loop or starve sibling listeners.
3. **Stuck-Callback Timeout & Concurrency Cap:** Optional `callback_timeout` cancels hung callbacks, and `max_concurrent_tasks` (default `1,024`) sheds excess dispatches with a `WARNING` log instead of exhausting RAM under burst load.
4. **SHA-256 Bounded LRU Deduplication:** Each hydrated event is hashed into a deterministic `dedup_key` checked against a fixed-size O(1) LRU cache (`dedup_max_size`, default `10,000`), suppressing duplicate deliveries across reconnects with flat memory usage.
5. **Silent-by-Default Library Logging:** The package attaches only `logging.NullHandler()` and never calls `logging.basicConfig()` or `print()`, leaving log formatting and destinations completely under your application's control.
