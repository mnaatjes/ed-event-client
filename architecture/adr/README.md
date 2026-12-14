---
title: "Architectural Decision Records Index: ed-event-client"
tags: ["architecture", "adr", "index", "madr", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Architectural Decision Records Index: `ed-event-client`

All Architectural Decision Records (ADRs) follow the **MADR 3.0** format and are **immutable** once accepted. If a decision changes, author a new numbered ADR (`NNNN_descriptive_slug.md`) that explicitly supersedes the prior record.

---

## Decision Ledger

| ID | Title | Status | Date | Supersedes |
| :--- | :--- | :--- | :--- | :--- |
| [ADR-0001](0001_copier_hexagonal_template_inheritance_on_initialized_repo.md) | Inheriting `python-hexagonal-template` via Copier on an Already-Initialized Repository | `accepted` | 2026-12-13 | — |
| [ADR-0002](0002_async_event_bus_invariants_and_ci_enforcement.md) | Asynchronous Content-Based Event Bus Invariants, Automated Pytest Governance, and CI Enforcement | `accepted` | 2026-12-13 | — |
| [ADR-0003](0003_pure_async_event_bus_core_design.md) | Pure Asynchronous Event Bus Core Engine Design (Phase A) | `accepted` | 2026-12-13 | — |
| [ADR-0004](0004_ed_client_core_integration_and_elite_event_client_facade.md) | `ed-client-core` Integration, Bounded `EventT` Facade, and 1:1 `ed-models` Enforcement (Phase B) | `accepted` | 2026-12-13 | — |
| [ADR-0005](0005_typed_control_plane_event_subscriptions.md) | Opt-In Typed Control-Plane Subscriptions on `EliteEventClient` | `accepted` | 2026-12-14 | — |
