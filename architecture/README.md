---
title: "Architecture Governance Index: ed-event-client"
tags: ["architecture", "governance", "unified-process", "index", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
---

# Architecture Governance Index: `ed-event-client`

This directory is the Single Source of Truth (SSoT) for internal engineering governance, architectural trade-off evaluations, risk management, and implementation blueprints for `ed-event-client`.

---

## Dual-Root Boundary

- **`docs/` (Customer / Operator Plane):** Reserved exclusively for living Diátaxis user manuals (`tutorials/`, `how-to/`, `reference/`, `explanation/`).
- **`architecture/` (Maintainer / Engineering Plane):** Retains strictly the six canonical Unified Process document types below.

---

## Canonical Directory Taxonomy

| Directory | UP Discipline | Document Standard | Status |
| :--- | :--- | :--- | :--- |
| [`rfcs/`](rfcs/) | Inception — Consensus | Collaborative Engineering RFCs | Active (`0001` drafted) |
| [`risk/`](risk/) | Project Management | Barry Boehm Master Risk Register ($RE = P \times I$) | Active (`risk-list.md`) |
| [`use-cases/`](use-cases/) | Requirements | RUP Use-Case Specifications (Cockburn Sea-Level) | Active (`UC-01`–`UC-04` drafted) |
| [`adr/`](adr/) | Analysis & Design | Immutable MADR 3.0 Decision Records | Indexed (`README.md`) |
| [`designs/`](designs/) | Analysis & Design | IEEE 1016 Software Design Documents (SDDs) | Pending Elaboration |
| [`api/`](api/) | Interface Contracts | OpenAPI 3.1 / AsyncAPI / Protocol Contracts | Pending Elaboration |
