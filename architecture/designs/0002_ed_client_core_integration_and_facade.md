---
title: "SDD-0002: ed-client-core Integration, Driven Stream Adapter, and EliteEventClient Facade (Phase B)"
tags: ["architecture", "design", "sdd", "phase-b", "ed-client-core", "ed-models", "hexagonal", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
status: "accepted"
---

# SDD-0002: `ed-client-core` Integration, Driven Stream Adapter, and `EliteEventClient` Facade (Phase B)

## 1. Context & Scope

Phase A (`SDD-0001` / `ADR-0003`) delivered the pure, dependency-free Asynchronous Content-Based Event Bus Core (`ProcessEventBusUseCase` / `AsyncEventBus`).

This Software Design Document specifies **Phase B**: connecting `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) strictly at the **Hexagonal Adapter and Bootstrap boundaries**, leaving `src/ed_event_client/core/` 100% free of `ed-*` external dependencies.

### 1.1 In Scope (Phase B)

- Pinning `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) in `pyproject.toml` (`[tool.uv.sources]`).
- Adding pure Driven Port `TelemetryStreamPort` (`src/ed_event_client/core/ports/driven/telemetry_stream_port.py`).
- Implementing Driven Ingestion Adapter `ClientCoreStreamAdapter` (`src/ed_event_client/adapters/driven/client_core_stream.py`) wrapping `ed_client_core.HydratedStream` and deriving deterministic `dedup_key` strings.
- Implementing Driving Facade `EliteEventClient` (`src/ed_event_client/adapters/driving/elite_event_client.py`) with bounded `EventT = TypeVar("EventT", bound=JournalEvent | StatusTelemetry)`, runtime `ed-models` subclass guard, and `start()` / `stop()` / `async with` background ingestion lifecycle.
- Wiring Composition Root factory in `src/ed_event_client/bootstrap/container.py` and re-exporting curated public symbols in `src/ed_event_client/__init__.py`.
- Adding 3 automated `ed-models` 1:1 enforcement tests under `tests/architecture/` and full offline integration tests under `tests/unit/`.

---

## 2. Hexagonal Boundary Topology (Phase B Additions)

```text
src/ed_event_client/
├── __init__.py                                      # Curated Top-Level Facade (sorted __all__)
├── core/
│   └── ports/
│       └── driven/
│           └── telemetry_stream_port.py             # TelemetryStreamPort(DrivenPort) [ZERO ed-* imports]
├── adapters/
│   ├── driven/
│   │   └── client_core_stream.py                    # ClientCoreStreamAdapter -> ed_client_core.HydratedStream
│   └── driving/
│       └── elite_event_client.py                    # EliteEventClient facade -> EventBusPort + TelemetryStreamPort
└── bootstrap/
    └── container.py                                 # Factory wiring AsyncEventBus + ClientCoreStreamAdapter + EliteEventClient
```

### Hexagonal Purity Invariant

- `src/ed_event_client/core/` (`domain/`, `ports/`, `use_cases/`) imports **zero** symbols from `ed_client_core`, `ed_models`, or `ed_transport`.
- All `ed_client_core` and `ed_models` imports live **exclusively** inside `adapters/` and `bootstrap/` (and top-level re-exports in `__init__.py`), verified continuously by `.importlinter` and `tests/architecture/test_boundaries.py`.

---

## 3. Component Specifications

### 3.1 Driven Port: `TelemetryStreamPort` (`core/ports/driven/telemetry_stream_port.py`)

Pure protocol inheriting from `DrivenPort` (zero external imports):

```python
@runtime_checkable
class TelemetryStreamPort(DrivenPort, Protocol):
    """Outbound port yielding (event, dedup_key) pairs from a live telemetry source."""

    def stream_events(self) -> AsyncIterator[tuple[object, str | None]]:
        """Yield hydrated event objects paired with optional deterministic dedup keys."""
        ...
```

### 3.2 Driven Adapter: `ClientCoreStreamAdapter` (`adapters/driven/client_core_stream.py`)

Wraps `ed_client_core.HydratedStream` (`v0.1.0`):

- Constructor accepts `config: StreamConfig | None = None` and optional `raw_stream: RawFrameStreamProtocol | None = None` (enabling 100% offline unit testing via fake frame iterators without touching network sockets).
- `stream_events()` iterates `async for item in HydratedStream(self._config, raw_stream=self._raw_stream):` and yields `(item, _compute_dedup_key(item))`.
- **Deterministic `dedup_key` Derivation (`_compute_dedup_key`):**
  - Uses SHA-256 hex digest over canonical payload representation (`type(item).__name__` + sorted JSON of `dataclasses.asdict(item)` when dataclass, fallback `repr(item)`).
  - Guarantees identical replayed frames (e.g., after an SSE reconnect overlap) produce the exact same `dedup_key` without assuming any single field exists on every `ed-models` class.

### 3.3 Driving Facade: `EliteEventClient` (`adapters/driving/elite_event_client.py`)

The ergonomic consumer entry point for **Your App**:

- **Bounded Type Parameter:**
  - `TelemetryEvent = JournalEvent | StatusTelemetry`
  - `EventT = TypeVar("EventT", bound=TelemetryEvent)`
- **Runtime 1:1 `ed-models` Guard (`_validate_telemetry_type`):**
  - Before delegating to `EventBusPort`, verifies `isinstance(event_type, type)` and `issubclass(event_type, (JournalEvent, StatusTelemetry))`; otherwise raises `InvalidSubscriptionError`.
  - Guarantees strings (`"FSDJump"`), Enums, and unrelated Python types (`dict`, `int`, `object`) are rejected fail-fast at both static type-check time (MyPy `--strict`) and runtime.
- **Public Methods:**
  - `on(event_type: type[EventT], *, predicate: EventPredicate[EventT] | None = None) -> EventDecorator[EventT]`
  - `subscribe(event_type: type[EventT], callback: EventCallback[EventT], *, predicate: EventPredicate[EventT] | None = None) -> SubscriptionHandle`
  - `async def wait_for(event_type: type[EventT], *, predicate: EventPredicate[EventT] | None = None, timeout: float | None = None) -> EventT`
  - `async def start() -> None`: Spawns a single strongly-referenced background ingestion task (`self._ingest_task`) reading `self._stream.stream_events()` and publishing each `(event, dedup_key)` into `self._bus.publish(event, dedup_key=dedup_key)`. Idempotent if already running.
  - `async def stop(*, drain_timeout: float | None = 5.0) -> None`: Cancels `self._ingest_task`, awaits its cancellation cleanly, and calls `await self._bus.close(drain_timeout=drain_timeout)`. Idempotent.
  - `async def drain(*, timeout: float | None = None) -> None`: Delegates to `self._bus.drain(timeout=timeout)`.
  - `async with EliteEventClient(...) as client:`: Calls `await self.start()` on `__aenter__` and `await self.stop()` on `__aexit__`.
- **Convenience Factory Constructor:**
  - `EliteEventClient.from_config(config: StreamConfig | None = None, *, dedup_max_size: int = 10_000, max_concurrent_tasks: int = 1_024, callback_timeout: float | None = None, raw_stream: RawFrameStreamProtocol | None = None) -> EliteEventClient` (wired via `Container`).

### 3.4 Curated Top-Level Facade (`src/ed_event_client/__init__.py`)

Explicit `as` re-exports in sorted `__all__` (verified by `test_event_bus_invariants.py`):

- `EliteEventClient`
- `EventBusClosedError`
- `EventBusError`
- `InvalidSubscriptionError`
- `StreamConfig`
- `SubscriptionHandle`
- `__version__`

---

## 4. Automated `ed-models` 1:1 Enforcement Suite (`tests/architecture/`)

New architecture test module `tests/architecture/test_ed_models_subscribability.py` enforces zero drift on every `ed-models` upgrade without any code generation or pre-processing:

1. **Pinned Version Alignment Test:** Verifies installed `ed-client-core` and `ed-models` versions match the versions pinned in `pyproject.toml` (`[tool.uv.sources]`).
2. **Exhaustive 1:1 Reflection Test:** Introspects every concrete `JournalEvent` subclass + `JournalEvent` itself + `StatusTelemetry` in the installed `ed-models` package and verifies 100% are accepted by `EliteEventClient.subscribe()`, while strings, Enums, and non-telemetry classes raise `InvalidSubscriptionError`.
3. **Envelope-to-Bus Routing Test:** Verifies that hydrated `JournalEvent` and `StatusTelemetry` objects emitted through `ClientCoreStreamAdapter` using an injected fake `RawFrameStreamProtocol` route through `EliteEventClient` with deduplication and reach `@on`, `subscribe`, and `wait_for` 100% offline.
