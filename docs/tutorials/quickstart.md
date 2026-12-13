---
title: "Quickstart: Your First Event Listener"
tags: ["docs", "tutorial", "quickstart", "asyncio", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Quickstart: Your First Event Listener

In this 5-minute tutorial, you will install `ed-event-client`, connect to a running `ed-telemetry` stream, and react to live *Elite Dangerous* events (`FSDJump` and `StatusTelemetry`) with full IDE type safety.

## Prerequisites

- Python **3.13+**
- A running `ed-telemetry` server (default `http://localhost:8080`)

## 1. Install `ed-event-client`

Add `ed-event-client` (along with `ed-models` for typed event classes) to your project using `uv`:

```bash
uv add "ed-event-client @ git+https://github.com/mnaatjes/ed-event-client.git"
```

## 2. Create Your First Listener Script

Save the following as `listen_jumps.py`:

```python
import asyncio

from ed_models import FSDJump, StatusTelemetry

from ed_event_client import StreamConfig, create_event_client


async def main() -> None:
    config = StreamConfig(
        base_url="http://localhost:8080",
        api_key=None,  # Set your API key string if ed-telemetry requires authentication
    )

    client = create_event_client(config=config)

    @client.on(FSDJump)
    async def on_jump(event: FSDJump) -> None:
        print(f"Arrived in {event.StarSystem} (distance: {event.JumpDist} ly)")

    @client.on(StatusTelemetry)
    async def on_status(status: StatusTelemetry) -> None:
        print(f"Status flags updated: {status.Flags}")

    async with client:
        # Keep running until Ctrl+C
        await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
```

## 3. Run It

```bash
uv run python listen_jumps.py
```

## What Just Happened?

1. `create_event_client(config=config)` wired the `ed-client-core` stream adapter and the internal `AsyncEventBus` into a ready-to-use `EliteEventClient`.
2. `@client.on(FSDJump)` registered your `async def` callback 1:1 with the `FSDJump` class from `ed-models`.
3. `async with client:` started background stream ingestion on entry and automatically cancelled the stream, drained in-flight callbacks, and closed the bus on exit (`Ctrl+C`).

## Next Steps

- Learn dynamic subscriptions, `wait_for()`, predicates, and log routing in [Subscription Patterns, Filtering & Logging](../how-to/subscription_patterns_and_logging.md).
- Inspect every parameter and exception in the [Public API Reference](../reference/public_api.md).
