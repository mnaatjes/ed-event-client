"""Offline socket-blocking guard ensuring deterministic unit tests (ADR-0002)."""

from __future__ import annotations

import socket
from typing import Any

import pytest


class NetworkAccessBlockedError(RuntimeError):
    """Raised when a unit test attempts to open a live network socket."""


@pytest.fixture(autouse=True)
def _block_network_sockets(monkeypatch: pytest.MonkeyPatch) -> None:
    """Block all live socket creation during unit tests."""

    def _guard(*_args: Any, **_kwargs: Any) -> Any:
        raise NetworkAccessBlockedError("Unit tests must remain 100% offline (ADR-0002)")

    monkeypatch.setattr(socket.socket, "connect", _guard)
    monkeypatch.setattr(socket, "create_connection", _guard)
