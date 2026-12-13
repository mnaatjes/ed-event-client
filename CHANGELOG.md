# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Initialized `ed-event-client` repository with standard `.gitignore`, `README.md`, and Unified Process `architecture/` governance scaffold.
- Authored Inception RFC `architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md` establishing the business-logic-independent Asynchronous, Typed, Content-Based Pub/Sub Event Bus inside Hexagonal Architecture.
- Initialized non-business-logic Barry Boehm Master Risk Register in `architecture/risk/risk-list.md` (`RISK-01`–`RISK-10`).
- Authored 4 non-business-logic RUP Use-Case Specifications (`UC-01`–`UC-04`) under `architecture/use-cases/`.
- Inherited `python-hexagonal-template` (`v0.1.6`) via non-destructive Copier copy (`.copier-answers.yml`, `pyproject.toml`, `.importlinter`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `scripts/verify.py`, walking skeleton, and `tests/architecture/test_boundaries.py`) and documented the procedure in `architecture/adr/0001_copier_hexagonal_template_inheritance_on_initialized_repo.md`.
