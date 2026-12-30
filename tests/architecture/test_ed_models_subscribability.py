"""Automated 1:1 ed-models subscribability and version alignment enforcement tests (ADR-0004)."""

from __future__ import annotations

import importlib.metadata
import tomllib
from enum import Enum
from pathlib import Path

import ed_models
import pytest
from ed_models import JournalEvent, StatusTelemetry

from ed_event_client import (
    InvalidSubscriptionError,
    create_event_client,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _collect_all_subclasses(base: type[object]) -> set[type[object]]:
    found: set[type[object]] = set()
    stack: list[type[object]] = list(base.__subclasses__())
    while stack:
        cls = stack.pop()
        if cls not in found:
            found.add(cls)
            stack.extend(cls.__subclasses__())
    return found


def test_ed_models_and_ed_client_core_versions_match_pyproject_pins() -> None:
    """Ensure installed ed-client-core and ed-models versions match pyproject.toml pins."""
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    sources = pyproject["tool"]["uv"]["sources"]

    core_src = sources["ed-client-core"]
    models_src = sources["ed-models"]
    expected_core = (core_src.get("tag") or core_src["rev"]).lstrip("v")
    expected_models = (models_src.get("tag") or models_src["rev"]).lstrip("v")

    installed_core = importlib.metadata.version("ed-client-core")
    installed_models = importlib.metadata.version("ed-models")

    assert (
        installed_core == expected_core
    ), f"ed-client-core version drift: installed {installed_core} != pinned {expected_core}"
    assert (
        installed_models == expected_models
    ), f"ed-models version drift: installed {installed_models} != pinned {expected_models}"


def test_every_ed_models_event_class_is_subscribable_one_to_one() -> None:
    """Introspect every JournalEvent subclass and StatusTelemetry in ed-models and verify 1:1."""
    # Ensure all ed_models modules/classes exported at package root are loaded
    _ = dir(ed_models)
    journal_subclasses = _collect_all_subclasses(JournalEvent)
    assert len(journal_subclasses) > 0, "Expected ed-models to define JournalEvent subclasses"

    all_valid_targets: list[type[JournalEvent] | type[StatusTelemetry]] = [
        JournalEvent,
        StatusTelemetry,
        *sorted(journal_subclasses, key=lambda c: c.__name__),
    ]

    client = create_event_client()

    async def noop(event: JournalEvent | StatusTelemetry) -> None:
        _ = event

    for target_cls in all_valid_targets:
        handle = client.subscribe(target_cls, noop)
        assert handle.is_active
        handle.unsubscribe()


def test_elite_event_client_rejects_strings_enums_and_non_telemetry_types() -> None:
    """Verify EliteEventClient fails fast on strings, Enums, and non-ed-models classes."""
    client = create_event_client()

    class DummyEnum(Enum):
        FSD_JUMP = "FSDJump"

    async def noop(event: object) -> None:
        _ = event

    invalid_targets: list[object] = ["FSDJump", DummyEnum, DummyEnum.FSD_JUMP, dict, int, object]
    for bad in invalid_targets:
        with pytest.raises(InvalidSubscriptionError):
            client.subscribe(bad, noop)  # type: ignore[arg-type]
        with pytest.raises(InvalidSubscriptionError):
            client.on(bad)  # type: ignore[arg-type]


def test_control_plane_dtos_are_subscribable_and_distinct_from_journal_event() -> None:
    """Verify ADR-0005 control DTOs are subscribable and never inherit from JournalEvent."""
    from ed_event_client import FileDeltaEvent, StreamConnectedEvent, TelemetryAuditEvent

    client = create_event_client()

    async def noop(event: object) -> None:
        _ = event

    for dto_cls in (StreamConnectedEvent, FileDeltaEvent, TelemetryAuditEvent):
        assert not issubclass(dto_cls, JournalEvent)
        handle = client.subscribe(dto_cls, noop)
        assert handle.is_active
        handle.unsubscribe()
