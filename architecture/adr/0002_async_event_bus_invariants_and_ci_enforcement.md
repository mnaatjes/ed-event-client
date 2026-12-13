---
title: "ADR-0002: Asynchronous Content-Based Event Bus Invariants, Automated Pytest Governance, and CI Enforcement"
adr_id: "ADR-0002"
status: "accepted"
authors: ["@mnaatjes"]
tags: ["architecture", "adr", "madr", "event-bus", "async", "ci-cd", "pytest", "ruff", "mypy", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
related_rfcs:
  - "architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md"
related_use_cases:
  - "architecture/use-cases/UC-01_register_decorator_callback.md"
  - "architecture/use-cases/UC-02_manage_dynamic_subscription_lifecycle.md"
  - "architecture/use-cases/UC-03_await_one_shot_event.md"
  - "architecture/use-cases/UC-04_isolate_callback_faults_and_deduplicate.md"
supersedes: []
---

# ADR-0002: Asynchronous Content-Based Event Bus Invariants, Automated Pytest Governance, and CI Enforcement

## 1. Context and Problem Statement

`ADR-0001` inherited the Hexagonal Architecture governance baseline from `python-hexagonal-template` (`v0.1.6`), providing `import-linter` (5 directional contracts covering `RISK-07`), 28 `pytest-archon` boundary tests, `pre-commit`, `ruff`, `mypy src/`, and GitHub Actions CI.

However, `RFC-0001`, `architecture/risk/risk-list.md` (`RISK-01`–`RISK-10`), and `architecture/use-cases/` (`UC-01`–`UC-04`) introduce **asynchronous, typed, content-based Pub/Sub Event Bus invariants** that the generic Hexagonal template does **not** yet enforce:

- **Critical Risk (`RISK-01`, $RE=16$):** Dangling `asyncio.create_task()` calls can be garbage-collected mid-flight or silently swallow unhandled exceptions.
- **Moderate Risks (`RISK-02`–`RISK-06`):** Blocking calls inside `async def` stall the event loop; cancelled/timed-out `wait_for()` futures leak orphaned subscribers; unbounded deduplication sets leak memory; failing predicates abort sibling dispatch; mutating the subscriber registry during iteration raises `RuntimeError`.
- **Library Hygiene (`RISK-08`–`RISK-10`, PEP 561, PEP 484/695):** `pytest-asyncio` is not yet configured; `mypy` is not yet `strict` or checking `tests/`; `py.typed` is not yet shipped or verified in CI wheels; root-logger mutation and state-store/reducer creep are unchecked.

We must extend `pyproject.toml`, `scripts/verify.py`, `tests/architecture/`, `tests/unit/`, and `.github/workflows/ci.yml` so every single Event Bus risk and use-case invariant is mechanically enforced before implementing the core bus.

---

## 2. Decision Drivers

1. **Preserve Copier Template Compatibility:** Layer Event-Bus enforcement *additively* (`tests/architecture/test_event_bus_invariants.py`, Ruff rules, MyPy strictness) without breaking the inherited `tests/architecture/test_boundaries.py` or `.importlinter`.
2. **Catch Async Hazards at Lint & Type-Check Time:** Use Ruff's `RUF006` (dangling `asyncio.create_task`), `ASYNC` (blocking calls in `async def`), and `mypy --strict` across `src/` and `tests/` to block `RISK-01` and `RISK-02` statically.
3. **100% Deterministic Offline Verification:** All behavioral concurrency and lifecycle invariants (`RISK-01`–`RISK-06`, `RISK-09`) must execute offline under an autouse socket-blocking guard in milliseconds.

---

## 3. Considered Options

1. **Option 1: Additive Event-Bus Governance Layer (`pyproject.toml` Ruff `RUF`/`ASYNC` + `mypy --strict` + `pytest-asyncio` + `tests/architecture/test_event_bus_invariants.py` + Offline Behavioral Matrix + CI Wheel Check)** *(Recommended)*
   - Complements inherited Hexagonal checks with targeted lint rules, AST invariants, behavioral concurrency tests, and wheel packaging verification.
2. **Option 2: Rely Solely on Inherited `python-hexagonal-template` Checks**
   - Rejected: leaves `RISK-01`–`RISK-06`, `RISK-08`–`RISK-10`, `pytest-asyncio`, `mypy --strict`, and `py.typed` completely unenforced.

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Additive Event-Bus Governance Layer on Top of Inherited Hexagonal Checks.**

### 4.1 Complete Invariant-to-Enforcement Traceability Matrix

| Source Traceability | Event-Bus Invariant | Enforcement Tool(s) | Exact Automated Check |
| :--- | :--- | :--- | :--- |
| **`RISK-01` ($RE=16$), `UC-04`** | No dangling `asyncio.create_task()` calls; strong task-set tracking & exception logging | `ruff` (`RUF006`) + `tests/unit/test_bus_fault_isolation.py` | Ruff `RUF006` statically rejects unstored `asyncio.create_task(...)` calls. Unit tests assert active task set drains to `0`, GC cannot drop in-flight tasks, and crashing callbacks are logged via `caplog` without breaking sibling subscribers. |
| **`RISK-02` ($RE=12$), `UC-04`** | No blocking calls inside `async def`; slow callbacks never stall ingestion | `ruff` (`ASYNC`) + `tests/unit/test_bus_fault_isolation.py` | Ruff `ASYNC` rules (`ASYNC100`–`ASYNC251`) statically block `time.sleep`, sync `open()`, and blocking subprocesses inside `async def`. Async unit test verifies a slow 100ms callback does not delay dispatch of the next event (< 10ms). |
| **`RISK-03` ($RE=12$), `UC-03`** | Zero orphaned `wait_for()` subscribers after resolution, `TimeoutError`, or `CancelledError` | `tests/unit/test_wait_for.py` | Unit tests assert `bus.subscriber_count == 0` after: (1) normal resolution, (2) `TimeoutError` expiry, and (3) explicit `task.cancel()` (`asyncio.CancelledError`). |
| **`RISK-04` ($RE=12$), `UC-04`** | Strictly bounded Idempotent Receiver deduplication cache (`O(max_size)`) | `tests/unit/test_dedup.py` | Unit test inserts `10 * max_size` unique keys and asserts `len(cache) == max_size`, oldest keys evicted first (LRU/FIFO), and recent duplicates suppressed. |
| **`RISK-05` ($RE=9$), `UC-01`** | Failing `predicate` is logged, evaluates as `False`, and never aborts sibling dispatch | `tests/unit/test_bus_predicates.py` | Unit test registers a raising predicate (`1 / 0`) alongside a healthy subscriber; asserts healthy subscriber still receives the event and error is logged via `caplog`. |
| **`RISK-06` ($RE=9$), `UC-02`** | Safe `subscribe()` / `unsubscribe()` during active dispatch iteration | `tests/unit/test_bus_subscriptions.py` | Unit test invokes `sub.unsubscribe()` and `bus.subscribe(...)` *from inside* a callback during dispatch; asserts zero `RuntimeError` and deterministic delivery. |
| **`RISK-07` ($RE=8$)** | Hexagonal boundary isolation (`core/` imports zero infrastructure) | `.importlinter` + `tests/architecture/test_boundaries.py` | **Already enforced** by inherited 5 `import-linter` contracts and 28 `pytest-archon` boundary tests. |
| **`RISK-08` ($RE=8$), RFC 2.2** | Zero state stores, reducers, or property-diff caches inside `core/` | `tests/architecture/test_event_bus_invariants.py` | AST/filesystem test bans filenames and top-level symbols matching `{"reducer", "reducers", "state_store", "state_engine", "snapshot", "projection"}` under `src/ed_event_client/core/`. |
| **`RISK-09` ($RE=6$), `UC-02`** | Strictly idempotent `sub.unsubscribe()` | `tests/unit/test_bus_subscriptions.py` | Unit test calls `sub.unsubscribe()` twice consecutively and asserts zero exception and zero future invocations. |
| **`RISK-10` ($RE=6$), RFC 2.2** | Library-safe logging (`NullHandler` only; zero `basicConfig` / `print` / import side effects) | `tests/architecture/test_event_bus_invariants.py` | AST check bans `logging.basicConfig` and `print` inside `src/ed_event_client/`. Fresh subprocess `python -c "import ed_event_client"` asserts empty stdout/stderr, zero root logger handlers added, and `NullHandler` present on `logging.getLogger("ed_event_client")`. |
| **RFC 2.2, PEP 484/695, `UC-01`** | Class-based generic routing (`@on(T)`, `subscribe(T, ...)`, `wait_for(T) -> T`) | `mypy --strict` (`src/` + `tests/`) | `mypy --strict` runs across both `src/` and `tests/`, statically proving generic event types flow end-to-end into callbacks and `wait_for` return values. |
| **PEP 561, PEP 8, PEP 517** | `py.typed` marker, sorted `__all__`, explicit `as` re-exports, wheel integrity | `ruff` (`F403`, `F405`, `RUF022`) + `tests/architecture/test_event_bus_invariants.py` + `.github/workflows/ci.yml` | Pytest verifies `src/ed_event_client/py.typed` and sorted `__all__` in `__init__.py`; CI runs `uv build --wheel` and asserts `ed_event_client/py.typed` is packaged inside `dist/*.whl`. |

---

### 4.2 Required Updates to `pyproject.toml`, `scripts/verify.py`, and CI

1. **`pyproject.toml`:**
   - Add `pytest-asyncio>=0.24.0` and `bump-my-version>=1.8.1` to `dev` extras.
   - Update `[tool.ruff]` `target-version = "py313"` and `select = ["E", "F", "W", "I", "B", "UP", "RUF", "ASYNC"]`.
   - Add `[tool.mypy]` with `python_version = "3.13"`, `strict = true`, `implicit_reexport = false`, `warn_unreachable = true`, `disallow_any_generics = true`.
   - Add `asyncio_mode = "strict"` and `asyncio_default_fixture_loop_scope = "function"` to `[tool.pytest.ini_options]`.
2. **`scripts/verify.py`:**
   - Expand MyPy gate from `mypy src/` to `mypy src/ tests/` so caller generic signatures in tests are strictly type-checked.
3. **`.github/workflows/event-bus-ci.yml` (Dedicated Event Bus CI Workflow):**
   - Create a separate GitHub Actions workflow (`Event Bus Governance & Behavioral CI`) so non-hexagonal checks appear as an independent PR status check alongside the Copier-managed `Downstream Hexagonal Boundary & Quality CI` workflow (`.github/workflows/ci.yml`), leaving `ci.yml` untouched for future `copier update` merges.
   - Execute Ruff async safety checks (`--select RUF,ASYNC`), Event Bus invariant & offline unit tests (`pytest tests/architecture/test_event_bus_invariants.py tests/unit/`), and `uv build --wheel` + `zipfile` verification asserting `ed_event_client/py.typed` and `ed_event_client/__init__.py` exist in `dist/*.whl`.
4. **`tests/unit/conftest.py`:**
   - Add autouse socket-blocking fixture guaranteeing all unit tests execute 100% offline.

---

### 4.3 Consequences

#### Positive Consequences
- **Critical Async Bugs Blocked at Lint Time:** Ruff `RUF006` and `ASYNC` mechanically prevent `RISK-01` and `RISK-02` before code even reaches pytest.
- **Zero Conflict with Copier Template:** All new architecture checks live in `tests/architecture/test_event_bus_invariants.py` and `.github/workflows/event-bus-ci.yml`, leaving `test_boundaries.py` and `.github/workflows/ci.yml` untouched for future `copier update`.
- **Clear PR Check Separation:** GitHub PR checks surface Event Bus governance and behavioral verification as a distinct status row separate from Hexagonal boundary enforcement.

#### Negative Consequences
- **Stricter Test Typing:** Running `mypy --strict` on `tests/` requires explicit return/parameter annotations on all test functions and fixtures.

---

## 5. Validation & Touchpoints

1. `pyproject.toml` & `uv.lock` — Add `pytest-asyncio`, `bump-my-version`, Ruff `RUF`/`ASYNC`, MyPy strict config, and Pytest strict async mode.
2. `src/ed_event_client/py.typed` & `src/ed_event_client/__init__.py` — Add PEP 561 marker, `logging.NullHandler()`, and sorted `__all__`.
3. `tests/architecture/test_event_bus_invariants.py` — Automate `RISK-08`, `RISK-10`, `py.typed`, and Top-Level Facade checks.
4. `tests/unit/conftest.py` — Autouse offline socket-blocking guard.
5. `scripts/verify.py` & `.github/workflows/event-bus-ci.yml` — Expand local MyPy gate to `src/ tests/` and isolate Event Bus lint, test, and wheel `py.typed` CI checks in a dedicated workflow.
