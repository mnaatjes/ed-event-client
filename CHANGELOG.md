# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-30

### Added
- Added `EliteEventClient.aclose()` async close alias (`FAC-03`) and documented it in `docs/reference/public_api.md` (`#8`).
- Added `tests/architecture/test_facade_invariants.py` (`FAC-01`, `FAC-03`, `FAC-10`, `#8`).

### Changed
- Bumped `ed-client-core` (`v0.2.1`), `ed-models` (`v0.2.2`), and `ed-transport` (`v0.3.1`) (`#8`).

### Removed
- Deleted unused `src/ed_event_client/adapters/driving/cli_health.py` stub and `Container.build_cli_health_adapter()` (`FAC-10`, `#8`).

## [0.2.0] - 2026-12-17

### Added
- Upgraded pinned `ed-client-core` to `v0.2.0` and added `GameProcessEvent` to `EliteEventClient` (`TelemetryEvent` union, runtime subscription validator, and top-level `__init__.py` exports) for typed `@on`, `subscribe`, and `wait_for` handling of host game lifecycle transitions ([ADR 0006](architecture/adr/0006_game_process_event_subscriptions.md), [SDD 0003](architecture/designs/0003_game_process_event_subscription_design.md), `#7`).

## [0.1.1] - 2026-12-14

### Added
- Upgraded pinned `ed-client-core` to `v0.1.1` and `ed-transport` to `v0.2.1` (RFC 7807 `ProblemDetailsDTO` + inner game-timestamp historical filtering).
- Expanded `EliteEventClient` (`TelemetryEvent` union and runtime validator) and top-level `__init__.py` exports to support opt-in `@on`, `subscribe`, and `wait_for` for `StreamConnectedEvent`, `FileDeltaEvent`, and `TelemetryAuditEvent` with zero `JournalEvent` leakage (ADR-0005).

## [0.1.0] - 2026-12-13

### Added

- Initialized `ed-event-client` repository with standard `.gitignore`, `README.md`, and Unified Process `architecture/` governance scaffold.
- Authored Inception RFC `architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md` establishing the business-logic-independent Asynchronous, Typed, Content-Based Pub/Sub Event Bus inside Hexagonal Architecture.
- Initialized non-business-logic Barry Boehm Master Risk Register in `architecture/risk/risk-list.md` (`RISK-01`–`RISK-10`).
- Authored 4 non-business-logic RUP Use-Case Specifications (`UC-01`–`UC-04`) under `architecture/use-cases/`.
- Inherited `python-hexagonal-template` (`v0.1.6`) via non-destructive Copier copy (`.copier-answers.yml`, `pyproject.toml`, `.importlinter`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `scripts/verify.py`, walking skeleton, and `tests/architecture/test_boundaries.py`) and documented the procedure in `architecture/adr/0001_copier_hexagonal_template_inheritance_on_initialized_repo.md`.
- Drafted and accepted MADR 3.0 `architecture/adr/0002_async_event_bus_invariants_and_ci_enforcement.md` mapping all Event Bus invariants (`RFC-0001`, `RISK-01`–`RISK-10`, `UC-01`–`UC-04`) to Ruff (`RUF006`, `ASYNC`), MyPy `--strict`, `pytest-asyncio`, `tests/architecture/test_event_bus_invariants.py`, offline socket guard, `scripts/verify.py`, and CI wheel verification.
- Implemented ADR-0002 governance layer: updated `pyproject.toml` (`pytest-asyncio`, `bump-my-version`, Ruff `RUF`/`ASYNC`, MyPy `--strict`), added `src/ed_event_client/py.typed` and `NullHandler` in `__init__.py`, created `tests/architecture/test_event_bus_invariants.py` and `tests/unit/conftest.py`, expanded `scripts/verify.py` to type-check `tests/`, and added dedicated `.github/workflows/event-bus-ci.yml` workflow for Event Bus invariants, offline unit tests, and wheel `py.typed` verification.
- Authored and accepted Phase A design documentation: plain-English Event Bus patterns primer (`architecture/notes/event_bus_patterns_primer.md`), `architecture/designs/0001_pure_async_event_bus_core.md` (SDD-0001), and `architecture/adr/0003_pure_async_event_bus_core_design.md` (ADR-0003).
- Implemented Phase A Pure Asynchronous Content-Based Event Bus Core (`core/domain/exceptions.py`, `core/domain/subscription.py`, `core/domain/deduplicator.py`, `core/ports/driving/event_bus_port.py`, `core/use_cases/event_bus.py`) supporting `@on`, `subscribe`/`unsubscribe`, `wait_for`, `BoundedDeduplicator`, `callback_timeout`, `max_concurrent_tasks`, fault isolation, graceful `drain`/`close`, and full offline unit test suite (`tests/unit/`).
- Authored and accepted Phase B design documentation: `architecture/designs/0002_ed_client_core_integration_and_facade.md` (SDD-0002), `architecture/adr/0004_ed_client_core_integration_and_elite_event_client_facade.md` (ADR-0004), and `architecture/notes/phase_b_wiring_and_lifecycle_primer.md`.
- Implemented Phase B `ed-client-core` (`v0.1.0`) and `ed-models` (`v0.2.1`) integration: added `TelemetryStreamPort`, `ClientCoreStreamAdapter` (with SHA-256 `dedup_key`), bounded `EliteEventClient` driving facade, `Container` / `create_event_client` Composition Root wiring, curated top-level `__init__.py` exports, `FakeTelemetryStreamAdapter`, automated 1:1 `ed-models` subscribability tests (`tests/architecture/test_ed_models_subscribability.py`), and offline end-to-end tests (`tests/unit/test_elite_event_client.py`).
- Authored 4-quadrant Diataxis user-facing documentation under `docs/` (`README.md`, `tutorials/quickstart.md`, `how-to/subscription_patterns_and_logging.md`, `reference/public_api.md`, `explanation/architecture_and_safety_model.md`) and updated `README.md`.
