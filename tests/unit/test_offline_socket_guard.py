"""Smoke test verifying live network sockets are blocked in tests/unit/ (ADR-0002)."""

from __future__ import annotations

import socket

import pytest

from tests.unit.conftest import NetworkAccessBlockedError


def test_offline_socket_guard_blocks_live_connections() -> None:
    """Verify live socket calls raise NetworkAccessBlockedError in tests/unit/."""
    with pytest.raises(NetworkAccessBlockedError):
        socket.create_connection(("127.0.0.1", 8080), timeout=0.1)
