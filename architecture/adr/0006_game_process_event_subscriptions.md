---
title: "ADR 0006: Typed `GameProcessEvent` Control-Plane Subscriptions"
status: "Accepted"
tags: ["adr", "architecture", "ed-event-client", "control-plane", "game-process"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  rfcs:
    - "https://github.com/mnaatjes/ed-telemetry/blob/main/architecture/rfcs/0001_game_process_monitor_and_cross_fleet_lifecycle_contract.md"
  designs:
    - "../designs/0003_game_process_event_subscription_design.md"
---

# ADR 0006: Typed `GameProcessEvent` Control-Plane Subscriptions

## 1. Context and Problem Statement

`ed-client-core` `v0.2.0` introduces `GameProcessEvent` (ADR 0006 in `ed-client-core`) for host OS game process lifecycle transitions (`STOPPED`, `RUNNING_ACTIVE`, `RUNNING_IDLE`, `STOPPED_CLEAN`, `STOPPED_CRASH_OR_KILL`) emitted by `ed-telemetry` `v1.2.0+` over `telemetry.lifecycle`.

In `ed-event-client`, `EliteEventClient._validate_telemetry_event_type()` enforces a strict allowlist of subscribable event types (`JournalEvent`, `StatusTelemetry`, `StreamConnectedEvent`, `FileDeltaEvent`, `TelemetryAuditEvent`). Without adding `GameProcessEvent` to this union and re-exporting it on `ed_event_client`, downstream applications cannot subscribe to game launch/exit/crash events via `client.on(GameProcessEvent)`, `client.subscribe(GameProcessEvent, ...)`, or `client.wait_for(GameProcessEvent)`.

---

## 2. Decision

1. Pin `ed-client-core` to `v0.2.0` in `pyproject.toml`.
2. Add `GameProcessEvent` to `TelemetryEvent` and `_validate_telemetry_event_type()` in `src/ed_event_client/adapters/driving/elite_event_client.py`.
3. Re-export `GameProcessEvent` from `src/ed_event_client/__init__.py` (`__all__`).

---

## 3. Consequences

- Downstream consumers (`ed-state-client`, `ed-integration-smoke`, overlays, dashboards) can subscribe to `GameProcessEvent` with full `mypy --strict` typing and predicate filtering (e.g., `predicate=lambda e: e.state == "STOPPED_CRASH_OR_KILL"`).
- Zero changes to the pure async event bus core (`core/use_cases/event_bus.py`) or hexagonal boundary contracts.
