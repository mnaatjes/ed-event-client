# `ed-event-client`

Asynchronous, typed, content-based Publish-Subscribe (Pub/Sub) event client for the *Elite Dangerous* telemetry ecosystem.

## Status

**Version:** `v0.1.0` (Phase A Pure Event Bus Core + Phase B `ed-client-core` `v0.1.0` / `ed-models` `v0.2.1` integration complete; 59/59 automated tests passing).

## Quickstart

```python
import asyncio

from ed_models import FSDJump

from ed_event_client import StreamConfig, create_event_client


async def main() -> None:
    client = create_event_client(StreamConfig(base_url="http://localhost:8080"))

    @client.on(FSDJump, predicate=lambda e: e.JumpDist > 10.0)
    async def on_long_jump(event: FSDJump) -> None:
        print(f"Jumped {event.JumpDist} ly to {event.StarSystem}")

    async with client:
        await asyncio.Event().wait()


asyncio.run(main())
```

## Capabilities

- **Typed Decorator Subscriptions (`@client.on(EventType)`):** Attach `async def` callbacks directly to `ed-models` classes (`JournalEvent`, any subclass, or `StatusTelemetry`) with optional synchronous `predicate` filter gates.
- **Dynamic Subscriptions (`subscribe` / `unsubscribe`):** Register and idempotently remove runtime subscribers cleanly via `SubscriptionHandle` (with `with` / `async with` context manager support).
- **One-Shot Awaiters (`await client.wait_for(EventType, timeout=...)`):** Bridge push events into sequential `async`/`await` workflows with guaranteed cleanup on resolution, timeout, or cancellation.
- **Idempotent Receiver (SHA-256 Sliding-Window Deduplication):** Suppresses duplicate event deliveries across stream reconnects using a bounded O(1) LRU cache.
- **Fault Isolation & Resource Bounds:** Isolates callback/predicate exceptions, enforces `max_concurrent_tasks` shedding, and supports optional `callback_timeout` cancellation for hung callbacks.

## Documentation

- **User Documentation (Diataxis):** [`docs/README.md`](docs/README.md)
  - **Tutorial:** [`docs/tutorials/quickstart.md`](docs/tutorials/quickstart.md)
  - **How-To Guide:** [`docs/how-to/subscription_patterns_and_logging.md`](docs/how-to/subscription_patterns_and_logging.md)
  - **API Reference:** [`docs/reference/public_api.md`](docs/reference/public_api.md)
  - **Explanation:** [`docs/explanation/architecture_and_safety_model.md`](docs/explanation/architecture_and_safety_model.md)
- **Internal Architecture & Governance:** [`architecture/README.md`](architecture/README.md) (`RFC-0001`, `SDD-0001`–`0002`, `ADR-0001`–`0004`, `RISK-01`–`10`, `UC-01`–`04`).
