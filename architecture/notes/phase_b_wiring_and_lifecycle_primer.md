---
title: "Phase B Wiring & Lifecycle Primer (How Live Telemetry Reaches Your Callback)"
tags: ["architecture", "notes", "primer", "phase-b", "ed-client-core", "lifecycle", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Phase B Wiring & Lifecycle Primer

This guide explains **how** Phase B connects live *Elite Dangerous* telemetry from `ed-client-core` into the Event Bus we built in Phase A—and how **Your App** starts, listens, and shuts down cleanly.

---

## 1. The 4 Actors in Phase B

- **The Game (`ed-telemetry` + `ed-client-core`):** Streams raw SSE frames and turns them into typed `ed-models` objects (`FSDJump`, `Docked`, `StatusTelemetry`).
- **The Stream Adapter (`ClientCoreStreamAdapter`):** Reads each hydrated object from `ed-client-core` and computes a fingerprint (`dedup_key`) so duplicates are ignored.
- **The Event Bus (`AsyncEventBus`):** Our Phase A engine—runs the Type Gate, Predicate Gate, deduplicator, and fault-isolated fan-out.
- **Your App (`EliteEventClient` + Your Callbacks):** Opens the client with `async with EliteEventClient(...)`, registers listeners (`@on`, `subscribe`, `wait_for`), and reacts to live events.

---

## 2. End-to-End Flow

```mermaid
sequenceDiagram
    participant App as Your App
    participant Client as EliteEventClient
    participant Adapter as ClientCoreStreamAdapter
    participant Core as ed-client-core (HydratedStream)
    participant Bus as The Event Bus
    participant CB as Your Callback

    App->>Client: async with EliteEventClient.from_config(StreamConfig(...))
    App->>Client: @client.on(FSDJump, predicate=lambda e: e.StarSystem == "Sol")
    Client->>Client: Verify FSDJump is a valid ed-models class (1:1 guard)
    Client->>Bus: Register Subscriber

    Note over Client,Core: Background ingestion loop started automatically
    Core-->>Adapter: Yield hydrated FSDJump object
    Adapter->>Adapter: Compute SHA-256 dedup_key
    Adapter-->>Client: Yield (FSDJump, dedup_key)
    Client->>Bus: await bus.publish(FSDJump, dedup_key=dedup_key)
    Bus->>CB: Schedule isolated asyncio.Task -> await callback(event)

    App->>Client: Exit async with block -> await client.stop()
    Client->>Client: Cancel stream task cleanly
    Client->>Bus: await bus.close() (cancel waiters, drain tasks)
```

---

## 3. Why `ed-models` Stays Out of `core/`

- **Inside `core/`:** `AsyncEventBus` knows nothing about Elite Dangerous—it just routes Python objects by class type (`isinstance`).
- **At the `EliteEventClient` edge:** `EliteEventClient` checks that every class you subscribe to is a real `JournalEvent` or `StatusTelemetry` from `ed-models`.
- **Result:** Upgrading `ed-models` automatically makes every new event class subscribable 1:1 with **zero** code generation, **zero** string typos, and **zero** changes to `AsyncEventBus`.
