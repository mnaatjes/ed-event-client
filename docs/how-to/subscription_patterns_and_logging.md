---
title: "How-To: Subscription Patterns, Filtering & Logging"
tags: ["docs", "how-to", "subscriptions", "predicates", "logging", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# How-To: Subscription Patterns, Filtering & Logging

Task-oriented recipes for solving common problems with `ed-event-client`.

---

## 1. Filter Events Before Your Callback Runs (`predicate`)

Pass a **synchronous** `predicate` function (`def` or `lambda`) to any pattern (`@client.on`, `client.subscribe`, or `client.wait_for`):

```python
from ed_models import FSDJump

from ed_event_client import create_event_client

client = create_event_client()


@client.on(FSDJump, predicate=lambda e: e.StarSystem == "Sol")
async def on_sol_arrival(event: FSDJump) -> None:
    print(f"Welcome home to {event.StarSystem}!")
```

- Predicates must be synchronous (`def` / `lambda`). Passing an `async def` predicate raises `InvalidSubscriptionError`.

---

## 2. Subscribe to All Journal Events (Wildcard)

Subscribe to the base class `JournalEvent` to receive every journal event subclass automatically:

```python
from ed_models import JournalEvent

from ed_event_client import create_event_client

client = create_event_client()


@client.on(JournalEvent)
async def on_any_journal_event(event: JournalEvent) -> None:
    print(f"Journal event received: {type(event).__name__}")
```

---

## 3. Attach and Detach Listeners Dynamically (`subscribe` / `unsubscribe`)

Use `client.subscribe(...)` when a listener only needs to exist for part of your application's lifetime:

```python
from ed_models import Docked

from ed_event_client import create_event_client

client = create_event_client()


async def on_docked(event: Docked) -> None:
    print(f"Docked at {event.StationName}")


# Option A: Manual revocation (safe to call multiple times)
handle = client.subscribe(Docked, on_docked)
handle.unsubscribe()

# Option B: Scoped context manager (auto-unsubscribes on exit)
with client.subscribe(Docked, on_docked):
    pass
```

---

## 4. Pause a Coroutine Until One Specific Event Arrives (`wait_for`)

Use `await client.wait_for(...)` to bridge push-based events into linear `async`/`await` logic:

```python
from ed_models import Docked

from ed_event_client import create_event_client


async def wait_for_station_docking() -> None:
    client = create_event_client()
    async with client:
        try:
            docked = await client.wait_for(
                Docked,
                predicate=lambda e: e.StationName == "Jameson Memorial",
                timeout=30.0,
            )
            print(f"Arrived at {docked.StationName}!")
        except TimeoutError:
            print("Did not dock within 30 seconds.")
```

- Waiters are automatically cleaned up on match, `TimeoutError`, or `asyncio.CancelledError`.

---

## 5. Protect Against Stuck Callbacks and Burst Load

Configure `callback_timeout` and `max_concurrent_tasks` when creating the client:

```python
from ed_event_client import StreamConfig, create_event_client

client = create_event_client(
    config=StreamConfig(base_url="http://localhost:8080"),
    callback_timeout=5.0,       # Cancel any single callback hanging > 5s (logs WARNING)
    max_concurrent_tasks=256,   # Shed excess dispatches if 256 callbacks are already active
    dedup_max_size=10_000,      # Bounded LRU window for duplicate frame suppression
)
```

---

## 6. Enable and Route `ed-event-client` Logs

`ed-event-client` attaches only `logging.NullHandler()` so it stays silent until **Your App** configures logging.

### Route Warnings & Errors to Console

```python
import logging

logging.basicConfig(
    level=logging.WARNING,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
```

### Route Full Debug Tracing to a Rotating File

```python
import logging
from logging.handlers import RotatingFileHandler

logger = logging.getLogger("ed_event_client")
logger.setLevel(logging.DEBUG)

handler = RotatingFileHandler("ed_events.log", maxBytes=5_000_000, backupCount=3)
handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s"))
logger.addHandler(handler)
```

- **`DEBUG`:** Subscription lifecycle, waiter cleanup, publish dispatch counts, and suppressed duplicates.
- **`WARNING`:** Callback exceeded `callback_timeout`, `max_concurrent_tasks` shedding, or `drain()` timeout straggler cancellation.
- **`ERROR`:** Unhandled exception inside a callback or predicate (isolated; sibling callbacks continue).
