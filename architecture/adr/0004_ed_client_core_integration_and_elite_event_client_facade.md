---
title: "ADR-0004: ed-client-core Integration, Bounded EventT Facade, and 1:1 ed-models Enforcement (Phase B)"
tags: ["architecture", "adr", "madr", "phase-b", "ed-client-core", "ed-models", "hexagonal", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
status: "accepted"
---

# ADR-0004: `ed-client-core` Integration, Bounded `EventT` Facade, and 1:1 `ed-models` Enforcement (Phase B)

- **Status:** `accepted`
- **Date:** 2026-12-13
- **Deciders:** Repository Owner (`mnaatjes`), Engineering Architecture Agent
- **Related Documents:**
  - `architecture/designs/0002_ed_client_core_integration_and_facade.md` (SDD-0002)
  - `architecture/adr/0003_pure_async_event_bus_core_design.md` (ADR-0003)
  - `architecture/notes/phase_b_wiring_and_lifecycle_primer.md`

---

## 1. Context and Problem Statement

Phase A established the pure, dependency-free `AsyncEventBus` Core. To make `ed-event-client` usable by *Elite Dangerous* consumers (`Your App`), Phase B must connect live hydrated telemetry from `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) into `AsyncEventBus` without violating Hexagonal Core isolation or introducing manual per-event boilerplate that drifts on `ed-models` upgrades.

---

## 2. Decision Drivers

- **Zero External Dependencies in `core/`:** `src/ed_event_client/core/` must continue to pass `.importlinter` with zero `ed-client-core` or `ed-models` imports.
- **Zero Recompilation on `ed-models` Upgrades:** Adding new events in `ed-models` must automatically yield 1:1 subscribability with zero code generation or manual enum updates.
- **Static + Runtime Type Safety:** `Your App` must get full IDE autocompletion on `event.<field>` while rejecting strings (`"FSDJump"`) and non-telemetry classes fail-fast.
- **100% Offline Testability:** All unit and integration tests must run cleanly under the autouse socket-blocking guard (`tests/unit/conftest.py`).

---

## 3. Considered Options

### Option 1: Hexagonal Adapter Boundary (`TelemetryStreamPort` + `ClientCoreStreamAdapter` + Bounded `EliteEventClient` Facade) (Recommended)

- Pin `ed-client-core` (`rev = "v0.1.0"`) and `ed-models` (`rev = "v0.2.1"`) in `pyproject.toml`.
- Keep `TelemetryStreamPort` in `core/ports/driven/` pure (`AsyncIterator[tuple[object, str | None]]`).
- Confine all `ed_client_core` and `ed_models` imports strictly to `adapters/` and `bootstrap/`.
- Bound `EventT = TypeVar("EventT", bound=JournalEvent | StatusTelemetry)` at `EliteEventClient` and enforce `issubclass(event_type, (JournalEvent, StatusTelemetry))` at runtime.
- Derive deterministic SHA-256 `dedup_key` inside `ClientCoreStreamAdapter` from canonical payload fields.

### Option 2: Import `ed-models` Directly Inside `core/domain/subscription.py`

- **Rejected:** Violates `core_domain_isolation` in `.importlinter` and couples the pure generic Event Bus Core to Elite Dangerous schema versions.

### Option 3: Code-Generate Per-Event Helper Methods (e.g., `on_fsd_jump()`, `on_docked()`)

- **Rejected:** Creates 280+ boilerplate methods requiring a pre-processing/regeneration pipeline every time `ed-models` changes.

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Hexagonal Adapter Boundary with Bounded `EliteEventClient` Facade and Automated Reflection Enforcement**, implemented per `architecture/designs/0002_ed_client_core_integration_and_facade.md`.

### Consequences

#### Positive Consequences
- **Zero Drift on `ed-models` Upgrades:** Upgrading `ed-models` requires only bumping the pin and running `scripts/verify.py`; the reflection test automatically validates all 280+ concrete classes.
- **Strict Hexagonal Isolation Preserved:** `core/` remains 100% pure Python stdlib.
- **Full Offline Integration Testing:** Injecting a fake `RawFrameStreamProtocol` into `ClientCoreStreamAdapter` tests the entire `ed-client-core` → `AsyncEventBus` → `EliteEventClient` pipeline with zero network sockets.

#### Negative Consequences
- **SHA-256 Payload Hashing Overhead:** Computing a deterministic `dedup_key` via canonical JSON hashing adds ~5–15 microseconds per frame, negligible compared to game journal cadence (~1–10 Hz).

---

## 5. Validation & Touchpoints (Upon Approval)

1. `pyproject.toml` & `uv.lock` — Pin `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) via `[tool.uv.sources]`.
2. `src/ed_event_client/core/ports/driven/telemetry_stream_port.py` — Add pure `TelemetryStreamPort(DrivenPort)`.
3. `src/ed_event_client/adapters/driven/client_core_stream.py` — Implement `ClientCoreStreamAdapter` wrapping `ed_client_core.HydratedStream` with deterministic `dedup_key`.
4. `src/ed_event_client/adapters/driving/elite_event_client.py`, `src/ed_event_client/bootstrap/container.py`, & `src/ed_event_client/__init__.py` — Implement `EliteEventClient`, Composition Root factory, and curated top-level exports.
5. `tests/architecture/test_ed_models_subscribability.py` & `tests/unit/test_elite_event_client.py` — Enforce pinned versions, 100% 1:1 `ed-models` subscribability, and offline end-to-end stream-to-callback routing.
