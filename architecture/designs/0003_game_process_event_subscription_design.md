---
title: "SDD 0003: `GameProcessEvent` Subscription Integration Design (`ed-event-client`)"
tags: ["sdd", "architecture", "ed-event-client", "control-plane", "game-process"]
created_at: "2026-12-17"
last_updated_at: "2026-12-17"
traceability:
  adrs:
    - "../adr/0006_game_process_event_subscriptions.md"
---

# SDD 0003: `GameProcessEvent` Subscription Integration Design (`ed-event-client`)

## 1. Executive Summary

This Software Design Document specifies the dependency upgrade, facade type union extension, public export, and test suite enabling typed `GameProcessEvent` subscriptions on `EliteEventClient`.

---

## 2. Module Changes

1. **`pyproject.toml`:** Update `[tool.uv.sources]` `ed-client-core` pin from `v0.1.1` to `v0.2.0`.
2. **`src/ed_event_client/adapters/driving/elite_event_client.py`:**
   - Import `GameProcessEvent` from `ed_client_core`.
   - Extend `TelemetryEvent` type alias and `_validate_telemetry_event_type()` `issubclass(...)` check to include `GameProcessEvent`.
3. **`src/ed_event_client/__init__.py`:**
   - Re-export `GameProcessEvent` in `__all__`.

---

## 3. Verification Plan (`tests/unit/test_game_process_subscriptions.py`)

1. `client.on(GameProcessEvent)` receives hydrated `GameProcessEvent` instances pushed through `TelemetryStreamPort`.
2. `client.subscribe(GameProcessEvent, ..., predicate=...)` filters by lifecycle state (e.g., `e.state == "STOPPED_CRASH_OR_KILL"`).
3. `await client.wait_for(GameProcessEvent, timeout=1.0)` resolves cleanly on matching transition.
4. All quality gates (`pytest`, `ruff check`, `ruff format --check`, `mypy`, `lint-imports`) pass.
