"""Automated Event-Bus architecture governance tests (ADR-0002)."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PKG_ROOT = REPO_ROOT / "src" / "ed_event_client"
CORE_ROOT = PKG_ROOT / "core"

BANNED_STATE_STEMS = {
    "projection",
    "projections",
    "reducer",
    "reducers",
    "snapshot",
    "snapshots",
    "state_engine",
    "state_store",
}


def test_pep561_py_typed_marker_exists() -> None:
    """Enforce PEP 561: package root ships py.typed marker."""
    assert (PKG_ROOT / "py.typed").is_file(), "PEP 561 py.typed marker is missing"


def test_top_level_facade_sorted_all_and_explicit_reexports() -> None:
    """Enforce PEP 8 / ADR-0002: sorted __all__, no wildcards, explicit `as` re-exports."""
    init_file = PKG_ROOT / "__init__.py"
    tree = ast.parse(init_file.read_text(encoding="utf-8"), filename=str(init_file))
    all_items: list[str] | None = None

    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "__all__":
                    assert isinstance(node.value, ast.List | ast.Tuple)
                    all_items = [
                        elt.value
                        for elt in node.value.elts
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str)
                    ]
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                assert alias.name != "*", f"Wildcard import forbidden in {init_file}"
                assert (
                    alias.asname is not None
                ), f"Explicit `as` re-export required in {init_file}: {alias.name}"

    assert all_items is not None, f"{init_file} must declare __all__"
    assert all_items == sorted(all_items), f"__all__ in {init_file} must be sorted"


def test_zero_state_or_reducer_creep_in_core() -> None:
    """Enforce RISK-08: zero state stores, reducers, snapshots, or projections in core/."""
    for path in CORE_ROOT.rglob("*"):
        if path.name == "__pycache__" or "__pycache__" in path.parts:
            continue
        stem = (path.stem if path.is_file() else path.name).lstrip("_").lower()
        assert stem not in BANNED_STATE_STEMS, (
            f"RISK-08 violation: stateful/reducer name detected in core/: "
            f"{path.relative_to(PKG_ROOT)}"
        )


def test_no_root_logger_mutation_or_print_in_library_core() -> None:
    """Enforce RISK-10: forbid logging.basicConfig() and print() outside CLI adapters."""
    for py_file in PKG_ROOT.rglob("*.py"):
        rel = py_file.relative_to(PKG_ROOT)
        if rel.parts[:2] == ("adapters", "driving") and "cli" in py_file.name:
            continue
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id == "print":
                    raise AssertionError(f"RISK-10: print() forbidden in library code ({rel})")
                if isinstance(node.func, ast.Attribute) and node.func.attr == "basicConfig":
                    raise AssertionError(
                        f"RISK-10: logging.basicConfig() forbidden in library code ({rel})"
                    )


def test_silent_import_and_null_handler_attached() -> None:
    """Enforce RISK-10: clean import with NullHandler and zero root logger handlers added."""
    check_script = (
        "import logging, ed_event_client; "
        "assert len(logging.getLogger().handlers) == 0, 'Root logger mutated on import'; "
        "pkg_handlers = logging.getLogger('ed_event_client').handlers; "
        "assert any(isinstance(h, logging.NullHandler) for h in pkg_handlers), "
        "'NullHandler missing on ed_event_client logger'"
    )
    result = subprocess.run(
        [sys.executable, "-c", check_script],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, f"Import hygiene check failed: {result.stderr}"
    assert result.stdout == "", f"Unexpected stdout on import: {result.stdout!r}"
    assert result.stderr == "", f"Unexpected stderr on import: {result.stderr!r}"
