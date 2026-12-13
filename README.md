# `ed-event-client`

Asynchronous, typed, content-based Publish-Subscribe (Pub/Sub) event client for the *Elite Dangerous* telemetry ecosystem.

## Status

**Phase:** Unified Process — **Inception** (Architecture & Specification Only; no implementation code yet).

## Architectural Identity

`ed-event-client` is a stateless **Doorbell (Push)** client built on **Hexagonal Architecture (Ports & Adapters)** consuming hydrated telemetry streams from `ed-client-core`:

- **Typed Decorator Subscriptions (`@client.on(EventType)`):** Attach sync or `async` callbacks directly to typed event classes with optional stateless `predicate` filter gates.
- **Dynamic Subscriptions (`subscribe` / `unsubscribe`):** Register and idempotently remove runtime subscribers cleanly.
- **One-Shot Awaiters (`await client.wait_for(EventType, timeout=...)`):** Bridge push events into sequential `async`/`await` workflows with automatic cleanup.
- **Idempotent Receiver (Sliding-Window Deduplication):** Suppresses duplicate event deliveries across stream reconnects.
- **Fire-and-Forget Fault Isolation:** Schedules callbacks via `asyncio.create_task()` so slow or crashing callbacks never stall stream ingestion.

## Architecture & Governance

All internal design decisions, risks, use-cases, and RFCs live strictly under [`architecture/`](architecture/README.md):

- **Governance Index:** [`architecture/README.md`](architecture/README.md)
- **Active RFC:** [`architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md`](architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md)
- **Risk Register:** [`architecture/risk/risk-list.md`](architecture/risk/risk-list.md)
- **Use-Cases:** [`architecture/use-cases/`](architecture/use-cases/)
- **ADR Index:** [`architecture/adr/README.md`](architecture/adr/README.md)
