---
title: "Event Bus Subscription Patterns Primer (Decorator, Dynamic, One-Shot Await)"
tags: ["architecture", "notes", "primer", "event-bus", "asyncio", "patterns", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Event Bus Subscription Patterns Primer

This guide explains **how** the three subscription patterns in `ed-event-client` work and **why** each exists—using plain language and zero Elite Dangerous specifics.

Every diagram and example uses three fixed actors:

- **Your App:** The code you write to register listeners and control lifecycle.
- **The Event Bus:** The in-process router that receives an Event and delivers it to matching listeners.
- **Your Callback:** The `async def` function you hand to **The Event Bus** to run when a matching Event arrives.

---

## 1. Quick Comparison: Which Pattern Should Your App Use?

| Pattern | Mental Model | Lifetime | Best Used When |
| :--- | :--- | :--- | :--- |
| **1. Decorator (`@bus.on(...)`)** | Permanent doorbell chime | Lives as long as **The Event Bus** | You always want **Your Callback** to react to an Event type. |
| **2. Dynamic (`bus.subscribe(...)`)** | Temporary radio tuner | Starts when you subscribe; stops when you call `handle.unsubscribe()` | You need to turn listening **on and off** at runtime (e.g., temporary UI widget, mission phase, or `with` block). |
| **3. One-Shot Await (`await bus.wait_for(...)`)** | Single-use alarm clock | Fires **once** (or times out), then automatically deletes itself | Your coroutine needs to **pause** and wait for one specific Event before moving to the next line of code. |

---

## 2. The Shared Foundation: Type Gate + Predicate Gate

Before **The Event Bus** notifies any listener, every incoming Event passes through **two fast gates** in order:

1. **Type Gate (`isinstance`):** **The Event Bus** checks whether the incoming Event is an instance of the registered Python class (or a subclass of it).
   - Registering a specific class (e.g., `JumpEvent`) matches only `JumpEvent` and its subclasses.
   - Registering a base class (e.g., `BaseEvent`) acts as a **wildcard** and matches every subclass automatically.
2. **Predicate Gate (`predicate(event)` — Optional):** If **Your App** supplied a synchronous `predicate` function, **The Event Bus** runs `predicate(event)`.
   - If it returns `True`, the Event passes.
   - If it returns `False`, **The Event Bus** skips this listener.
   - **Rule:** Predicates are **synchronous** (`def` or `lambda`), fast, and side-effect-free. They answer a single yes/no question: *"Does this specific Event matter to this listener?"*

```mermaid
flowchart LR
    E["Incoming Event"] --> T{"Gate 1: isinstance(event, TargetType)?"}
    T -- No --> S1["Skip Listener"]
    T -- Yes --> P{"Gate 2: predicate(event) is True?"}
    P -- No --> S2["Skip Listener"]
    P -- Yes --> D["Deliver to Listener"]
```

---

## 3. Pattern 1: Declarative Decorator (`@bus.on(...)`)

### What It Does

**Your App** places `@bus.on(EventType)` directly above an `async def` function. When Python loads that function, **The Event Bus** records it as a permanent Subscriber and hands the original function right back unchanged.

### Underlying Principle: Inversion of Control ("Don't Call Us, We'll Call You")

Instead of **Your App** running a `while True:` loop checking for Events, **Your App** hands **Your Callback** to **The Event Bus**. **The Event Bus** owns the loop and calls **Your Callback** only when a matching Event arrives.

### How It Flows

```mermaid
sequenceDiagram
    participant App as Your App
    participant Bus as The Event Bus
    participant CB as Your Callback

    Note over App,Bus: Registration Time (happens once at startup)
    App->>Bus: @bus.on(AlertEvent, predicate=lambda e: e.severity == "HIGH")
    Bus->>Bus: Validate Callback is async def & predicate is sync
    Bus-->>App: Return original function unmodified

    Note over App,CB: Dispatch Time (happens on every matching Event)
    App->>Bus: await bus.publish(AlertEvent(severity="HIGH"))
    Bus->>Bus: Pass Type Gate + Predicate Gate
    Bus->>CB: Schedule asyncio.Task -> await callback(event)
```

### Key Rules to Remember

1. **Original Function Stays Untouched:** Because `@bus.on(...)` returns **Your Callback** unmodified, you can still call `await my_handler(fake_event)` directly in your own unit tests.
2. **Fail Fast on Misuse:** Passing a regular synchronous `def` function (not `async def`) or an `async def` predicate raises `TypeError` immediately at registration time—never silently at runtime.

---

## 4. Pattern 2: Dynamic Subscription (`subscribe` / `unsubscribe`)

### What It Does

**Your App** calls `handle = bus.subscribe(EventType, callback)` at runtime. **The Event Bus** returns a `SubscriptionHandle` object. Later, **Your App** calls `handle.unsubscribe()` (or exits a `with bus.subscribe(...):` block) to detach **Your Callback** cleanly.

### Underlying Principle: Explicit Resource Ownership (Handle / Disposable Pattern)

Long-running applications constantly create and destroy temporary components (a dialog window, a background monitor, a single-task worker). If a component forgets to detach its Callback—or cannot detach it—**The Event Bus** holds a reference forever, causing a **memory leak**.

Returning an explicit `SubscriptionHandle` gives **Your App** a single, safe token to revoke the subscription without needing to remember the original callback or event type.

### How It Flows

```mermaid
sequenceDiagram
    participant App as Your App
    participant Bus as The Event Bus
    participant CB as Your Callback

    App->>Bus: handle = bus.subscribe(AlertEvent, my_callback)
    Bus-->>App: Return SubscriptionHandle

    App->>Bus: await bus.publish(AlertEvent("first"))
    Bus->>CB: Schedule asyncio.Task -> await my_callback(event)

    App->>Bus: handle.unsubscribe()
    Bus->>Bus: Remove Subscriber entry (idempotent)

    App->>Bus: await bus.publish(AlertEvent("second"))
    Note over Bus,CB: my_callback is NOT called
```

### Key Rules to Remember

1. **Idempotent Cleanup:** Calling `handle.unsubscribe()` twice (or ten times) is always safe and never raises an error.
2. **Snapshot Isolation (Safe Self-Unsubscribe):** Before **The Event Bus** loops over Subscribers to deliver an Event, it copies the current subscriber list into a frozen tuple. If **Your Callback** calls `handle.unsubscribe()` *while* handling an Event, it cannot crash the active dispatch loop.
3. **Context Manager Support:** Using `with bus.subscribe(AlertEvent, my_callback):` guarantees `unsubscribe()` runs automatically when the block exits—even if an exception occurs.

---

## 5. Pattern 3: One-Shot Coroutine Await (`await bus.wait_for(...)`)

### What It Does

**Your App** calls `event = await bus.wait_for(EventType, predicate=..., timeout=5.0)`. **Your App** pauses right on that line until **one** matching Event arrives (returning that Event) or the timeout expires (raising `TimeoutError`).

### Underlying Principle: Future / Promise Synchronization

Patterns 1 and 2 are **push-based** (reactive): **The Event Bus** calls your code later.
Pattern 3 bridges push-based Events into **linear, sequential `async`/`await` code** using Python's `asyncio.Future`.

Under the hood, **The Event Bus** creates an empty box (`asyncio.Future`), puts it on a temporary one-shot waitlist, and lets **Your App** `await` that box. The first matching Event drops into the box (`future.set_result(event)`), waking **Your App** up and immediately removing the box from the waitlist.

### How It Flows

```mermaid
sequenceDiagram
    participant App as Your App (Coroutine)
    participant Bus as The Event Bus

    App->>Bus: event = await bus.wait_for(DockedEvent, timeout=10.0)
    Bus->>Bus: Create asyncio.Future & add to one-shot waiters
    Note over App: Coroutine pauses here (does NOT block event loop)

    Bus->>Bus: publish(DockedEvent) arrives -> passes Type + Predicate Gates
    Bus->>Bus: future.set_result(event) & remove waiter
    Bus-->>App: Resume coroutine with DockedEvent object
```

### Key Rules to Remember

1. **Zero Leaked Waiters (`try ... finally`):** Whether `wait_for` succeeds, hits `TimeoutError`, or gets cancelled (`asyncio.CancelledError`), the `finally:` block **always** removes the temporary `Future` from **The Event Bus**.
2. **Single Resolution:** Once the `Future` receives its first matching Event, it is marked done and removed—it will never fire a second time.
3. **Non-Blocking Pause:** `await bus.wait_for(...)` yields control back to Python's `asyncio` event loop, so all other Subscribers and tasks keep running normally while **Your App** waits.

---

## 6. Five Safety Nets Protecting All Three Patterns

No matter which pattern **Your App** uses, **The Event Bus** enforces five internal safety nets automatically:

1. **Strong-Reference Task Tracking (`RISK-01`):** Whenever **The Event Bus** schedules **Your Callback** with `asyncio.create_task()`, it stores the `Task` inside an internal `set` until the task finishes. This stops Python's garbage collector from silently killing in-flight Callbacks mid-execution.
2. **Fault Isolation (`RISK-03`):** If **Your Callback** (or a `predicate`) raises an unhandled exception, **The Event Bus** catches and logs it at `ERROR`. The broken Callback never crashes **The Event Bus** and never stops other healthy Callbacks from receiving the same Event.
3. **Stuck-Callback Timeout & Concurrency Cap:** **The Event Bus** supports an optional `callback_timeout` to cancel hung Callbacks and enforces a hard `max_concurrent_tasks` ceiling (default `1,024`). If either limit is hit, **The Event Bus** logs a `WARNING` and reclaims resources instead of exhausting RAM.
4. **Bounded Idempotent Deduplication (`RISK-05`):** When an Event is published with a deduplication key, **The Event Bus** checks a fixed-size memory window (LRU cache). Duplicates are dropped silently, and memory stays flat forever.
5. **Silent-by-Default Library Logging (`RISK-10`):** **The Event Bus** attaches only `logging.NullHandler()`. **Your App** stays in full control of log formatting and verbosity (`DEBUG` for lifecycle/dispatch, `WARNING` for timeouts/shedding, `ERROR` for isolated crashes).
