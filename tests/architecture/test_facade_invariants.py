"""Standardized facade compliance tests (FAC-01, FAC-03, FAC-10)."""

from __future__ import annotations

from pathlib import Path

import ed_event_client


def test_facade_invariants_fac01_fac03_fac10() -> None:
    """FAC-01, FAC-03, FAC-10: __all__ sorted, aclose/__aenter__/__aexit__, no cli_health."""
    assert "__version__" in ed_event_client.__all__
    assert list(ed_event_client.__all__) == sorted(ed_event_client.__all__)
    assert hasattr(ed_event_client.EliteEventClient, "aclose")
    assert hasattr(ed_event_client.EliteEventClient, "__aenter__")
    assert hasattr(ed_event_client.EliteEventClient, "__aexit__")
    cli_health = Path(ed_event_client.__file__).parent / "adapters" / "driving" / "cli_health.py"
    assert not cli_health.exists()
