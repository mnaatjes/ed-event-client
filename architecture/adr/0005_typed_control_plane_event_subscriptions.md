---
title: "ADR-0005: Opt-In Typed Control-Plane Subscriptions on EliteEventClient"
tags: ["architecture", "adr", "madr", "control-plane", "ed-client-core", "ed-event-client"]
created_at: "2026-12-14"
last_updated_at: "2026-12-14"
status: "accepted"
---

# ADR-0005: Opt-In Typed Control-Plane Subscriptions on `EliteEventClient`

- **Status:** `accepted`
- **Date:** 2026-12-14
- **Deciders:** Repository Owner (`mnaatjes`), Engineering Architecture Agent
- **Target Release:** `v0.1.1` (depends on `ed-client-core v0.1.1`, `ed-transport v0.2.1`)
- **Related Documents:**
  - `ed-client-core` ADR-0005 (`0005_control_plane_dtos_and_inner_timestamp_filtering.md`)
  - `architecture/adr/0004_ed_client_core_integration_and_elite_event_client_facade.md`
  - `architecture/designs/0002_ed_client_core_integration_and_facade.md`

---

## 1. Context and Problem Statement

With `ed-client-core` (`v0.2.0`, ADR-0005) hydrating `ed-telemetry`'s non-game control-plane emissions into 3 immutable frozen DTOs (`StreamConnectedEvent`, `FileDeltaEvent`, `TelemetryAuditEvent`), `ed-event-client` consumers need the ability to subscribe to these control-plane signals using the exact same 3 patterns (`@client.on`, `client.subscribe`, `await client.wait_for`)—for example:

- Driving an immediate UI "Connected" status indicator via `await client.wait_for(StreamConnectedEvent, timeout=5.0)`.
- Triggering companion snapshot refreshes via `client.subscribe(FileDeltaEvent, ...)`.
- Surfacing chronological daemon hiccups (`line_quarantined`, `retry_backoff`, `part_rollover`) via `@client.on(TelemetryAuditEvent, predicate=...)`.

At the same time, `@client.on(JournalEvent)` must remain **100% pure gameplay** with zero control-plane leakage, and `src/ed_event_client/core/` must remain **100% free** of external `ed-*` dependencies.

---

## 2. Decision Drivers

- **Zero Changes to Hexagonal Core (`core/`):** `AsyncEventBus` is already fully generic; all type-bound extensions must occur strictly at the Driving Facade (`adapters/driving/elite_event_client.py`) and Top-Level Facade (`__init__.py`).
- **Strict Gameplay Isolation:** None of the 3 control-plane DTOs inherit from `JournalEvent` or `StatusTelemetry`, guaranteeing `@client.on(JournalEvent)` never receives control frames.
- **Unified Developer UX:** Consumers import `StreamConnectedEvent`, `FileDeltaEvent`, and `TelemetryAuditEvent` directly from `ed_event_client` without needing direct `ed_client_core` imports.
- **Automated Regression Enforcement:** Architecture and offline unit tests must prove 1:1 subscribability of all `ed-models` classes AND all 3 control-plane DTOs while rejecting strings, Enums, and arbitrary classes.

---

## 3. Considered Options

### Option 1: Expand `TelemetryEvent` Union at `EliteEventClient` and Re-Export Control DTOs from `ed_event_client` (Recommended)

- Pin `ed-client-core` to `rev = "v0.2.0"` in `pyproject.toml`.
- Expand `TelemetryEvent` in `src/ed_event_client/adapters/driving/elite_event_client.py`:
  ```python
  type TelemetryEvent = (
      JournalEvent
      | StatusTelemetry
      | StreamConnectedEvent
      | FileDeltaEvent
      | TelemetryAuditEvent
  )
  ```
- Update `_validate_telemetry_event_type()` to accept `(JournalEvent, StatusTelemetry, StreamConnectedEvent, FileDeltaEvent, TelemetryAuditEvent)`.
- Re-export `FileDeltaEvent`, `StreamConnectedEvent`, and `TelemetryAuditEvent` from `src/ed_event_client/__init__.py` in sorted `__all__`.

### Option 2: Add Separate Methods (`on_audit()`, `on_connected()`, `on_file_delta()`)

- **Rejected:** Fragments the uniform 3-pattern API (`on`, `subscribe`, `wait_for`), duplicates predicate/handle/waiter plumbing, and breaks the typed Pub/Sub design established in `RFC-0001`.

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Expand `TelemetryEvent` Union at `EliteEventClient` and Re-Export Control DTOs.**

### Consequences

#### Positive Consequences
- **Zero Core Modifications:** `core/domain/`, `core/ports/`, and `core/use_cases/` require zero line changes and retain 100% Hexagonal purity.
- **Consistent 3-Pattern UX:** `@client.on`, `client.subscribe`, and `await client.wait_for` work identically for both gameplay models and opt-in control-plane DTOs.
- **Zero Pollution:** Existing `@client.on(JournalEvent)` and `@client.on(StatusTelemetry)` callbacks remain strictly isolated from control-plane events.

#### Negative Consequences
- **Sequenced Dependency Release:** Implementation of this ADR is blocked on merging and releasing `ed-client-core v0.2.0` first.

---

## 5. Implementation & Test Touchpoints (Upon Approval & `ed-client-core v0.2.0` Release)

1. `pyproject.toml` & `uv.lock` *(Modify)* — Bump `ed-client-core` pin from `v0.1.0` to `v0.2.0`.
2. `src/ed_event_client/adapters/driving/elite_event_client.py` *(Modify)* — Expand `TelemetryEvent` union and `_validate_telemetry_event_type()`.
3. `src/ed_event_client/__init__.py` *(Modify)* — Re-export `FileDeltaEvent`, `StreamConnectedEvent`, and `TelemetryAuditEvent` in sorted `__all__`.
4. `tests/architecture/test_ed_models_subscribability.py` & `tests/unit/test_elite_event_client.py` *(Modify)* — Verify opt-in subscription to all 3 control DTOs, zero leakage into `@client.on(JournalEvent)`, and inner-timestamp historical filtering.
5. `docs/` *(Modify)* — Document `StreamConnectedEvent`, `FileDeltaEvent`, and `TelemetryAuditEvent` in `docs/reference/public_api.md` and `docs/how-to/subscription_patterns_and_logging.md`; bump to `v0.2.0`.
