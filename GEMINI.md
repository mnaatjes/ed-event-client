# Context & Developer Guide: `ed-event-client`

Asynchronous, typed, content-based Pub/Sub event client for the Elite Dangerous telemetry ecosystem

## Tooling & Verification Commands

```bash
.venv/bin/ruff check .
.venv/bin/mypy src/ scripts/ tests/
.venv/bin/lint-imports
.venv/bin/pytest
```

## Public Surfaces & Availability

* **Python Interpreter:** `.venv/bin/python` (`Python >=3.13`)
* **Facade (`__all__`):** 12 exports (`EliteEventClient, EventBusClosedError, EventBusError, FileDeltaEvent, GameProcessEvent, InvalidSubscriptionError`, ...)
* **CLI:** None
* **MCP:** None

## Key Documentation Paths

* `docs/README.md`
* `docs/explanation/architecture_and_safety_model.md`
* `docs/how-to/subscription_patterns_and_logging.md`
* `docs/reference/hexagonal_rules.md`
* `docs/reference/public_api.md`
* `architecture/README.md`
* `architecture/adr/0001_copier_hexagonal_template_inheritance_on_initialized_repo.md`
* `architecture/adr/0002_async_event_bus_invariants_and_ci_enforcement.md`
* `architecture/adr/0003_pure_async_event_bus_core_design.md`
* `architecture/adr/0004_ed_client_core_integration_and_elite_event_client_facade.md`
