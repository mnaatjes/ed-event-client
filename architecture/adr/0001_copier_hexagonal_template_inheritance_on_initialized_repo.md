---
title: "ADR-0001: Inheriting python-hexagonal-template via Copier on an Already-Initialized Repository"
adr_id: "ADR-0001"
status: "accepted"
authors: ["@mnaatjes"]
tags: ["architecture", "adr", "madr", "copier", "hexagonal", "template", "governance", "ed-event-client"]
created_at: "2026-12-13"
last_updated_at: "2026-12-13"
related_rfcs:
  - "architecture/rfcs/0001_hexagonal_content_based_async_event_bus_architecture.md"
supersedes: []
---

# ADR-0001: Inheriting `python-hexagonal-template` via Copier on an Already-Initialized Repository

## 1. Context and Problem Statement

`ed-event-client` was initialized on `main` (`f0e1f75`) during Inception with Unified Process documentation (`architecture/rfcs/0001_...`, `architecture/risk/risk-list.md`, `architecture/use-cases/UC-01..04`), `README.md`, `CHANGELOG.md`, and `.gitignore`.

Per `RFC-0001`, `ed-event-client` must adopt **Hexagonal Architecture (Ports & Adapters)** with automated boundary enforcement (`import-linter`, `pytest-archon`, `mypy --strict`, `ruff`, `scripts/verify.py`, and GitHub Actions CI) inherited from [`https://github.com/mnaatjes/python-hexagonal-template.git`](https://github.com/mnaatjes/python-hexagonal-template.git) (`v0.1.6`) via **Copier**.

Because `python-hexagonal-template`'s `copier.yaml` defines post-copy `_tasks` (`git init`, `uv sync --all-extras`, `uv run pre-commit install`, `git add -A`, `git commit`) and renders `README.md` and `.gitignore`, running a naive `copier copy --trust` on an already-initialized repository would:
1. Trigger unintended auto-commits directly on the working branch before review.
2. Overwrite our Inception `README.md` and `.gitignore`.
3. Risk colliding with our already-authored `architecture/` UP directory if `include_architecture_governance=true`.

---

## 2. Decision Drivers

1. **Preserve Existing UP Inception Assets:** Never overwrite `architecture/`, `CHANGELOG.md`, `README.md`, or `.gitignore`.
2. **Retain Upstream Copier Updateability:** Generate a valid `.copier-answers.yml` pinned to `_commit: v0.1.6` so future `copier update` runs can pull upstream Hexagonal governance improvements.
3. **Clean PR-Driven Git History:** Execute template inheritance on a dedicated feature branch (`feat/inherit-hexagonal-template`) with manual verification (`uv sync --all-extras`, `uv run python scripts/verify.py`) prior to committing and opening PR #1.

---

## 3. Considered Options

1. **Option 1: Non-Destructive `copier copy --defaults --skip-tasks -s README.md -s .gitignore` with `include_architecture_governance=false`** *(Chosen)*
   - Skips destructive/auto-commit `_tasks` (`-T` / `--skip-tasks`), preserves existing `README.md` and `.gitignore` (`-s`), leaves `architecture/` untouched (`include_architecture_governance=false`), and writes `.copier-answers.yml` cleanly.
2. **Option 2: Naive `copier copy --trust --overwrite`**
   - Rejected: overwrites existing Inception `README.md`/`.gitignore` and executes uncontrolled `git add -A && git commit` inside `_tasks`.
3. **Option 3: Manual Copy-Paste of Hexagonal Config Files Without Copier**
   - Rejected: forfeits `.copier-answers.yml` and automated `copier update` synchronization with `python-hexagonal-template`.

---

## 4. Decision Outcome

**Chosen Option:** **Option 1 — Non-Destructive Copier Copy (`--defaults --skip-tasks -s README.md -s .gitignore`) on Feature Branch `feat/inherit-hexagonal-template`.**

### 4.1 Reproducible Procedure for Already-Initialized Repositories

1. **Isolate on a Feature Branch:**
   ```bash
   git checkout -b feat/inherit-hexagonal-template
   ```
2. **Execute Non-Destructive Copier Copy:**
   ```bash
   copier copy --defaults --skip-tasks \
     -s README.md -s .gitignore \
     -d project_name="ED Event Client" \
     -d project_slug="ed-event-client" \
     -d package_name="ed_event_client" \
     -d project_description="Asynchronous, typed, content-based Pub/Sub event client for the Elite Dangerous telemetry ecosystem" \
     -d author_name="Michael Naatjes" \
     -d author_email="mnaatjes@users.noreply.github.com" \
     -d python_version="3.13" \
     -d include_architecture_governance=false \
     https://github.com/mnaatjes/python-hexagonal-template.git .
   ```
3. **Manually Run Skipped Environment Setup Tasks:**
   ```bash
   uv sync --all-extras
   uv run pre-commit install
   ```
4. **Verify All Hexagonal Governance Gates:**
   ```bash
   uv run python scripts/verify.py
   ```
5. **Commit Cleanly & Open PR:** Commit `.copier-answers.yml`, `pyproject.toml`, `.importlinter`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `scripts/verify.py`, walking skeleton `src/ed_event_client/`, `tests/architecture/test_boundaries.py`, and this ADR on the feature branch.

### 4.2 Consequences

#### Positive Consequences
- **Zero Data Loss:** Existing UP Inception specs (`RFC-0001`, `risk-list.md`, `UC-01`–`UC-04`), `README.md`, `CHANGELOG.md`, and `.gitignore` remain completely intact.
- **Full Hexagonal Governance Day One:** Inherits `.importlinter` (5 directional contracts), `tests/architecture/test_boundaries.py` (`pytest-archon`), `.gemini/rules/hexagonal_invariants.md`, `scripts/verify.py`, and `.github/workflows/ci.yml`.
- **Upstream Trackability:** `.copier-answers.yml` pins `v0.1.6`, enabling future `copier update` migrations.

#### Negative Consequences
- **Manual Skipped-File Reconciliation:** Any future `copier update` changes to `README.md` or `.gitignore` must be merged intentionally if desired.

---

## 5. Validation & Touchpoints

1. `.copier-answers.yml` — Verifies `_src_path` and `_commit: v0.1.6`.
2. `.importlinter`, `pyproject.toml`, `scripts/verify.py`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml` — Inherited Hexagonal governance & CI toolchain.
3. `src/ed_event_client/` & `tests/architecture/test_boundaries.py` — Walking skeleton passing all 5 `import-linter` contracts, MyPy, Ruff, and `pytest`.
