"""Composition root wiring adapters and interactors into executable runtime services."""

from __future__ import annotations

from ed_client_core import RawFrameStreamProtocol, StreamConfig

from ed_event_client.adapters.driven.client_core_stream import ClientCoreStreamAdapter
from ed_event_client.adapters.driven.system_probe import OsSystemProbeAdapter
from ed_event_client.adapters.driving.cli_health import CliHealthAdapter
from ed_event_client.adapters.driving.elite_event_client import EliteEventClient
from ed_event_client.core.ports.driven.probe_port import SystemProbePort
from ed_event_client.core.ports.driven.telemetry_stream_port import TelemetryStreamPort
from ed_event_client.core.ports.driving.event_bus_port import EventBusPort
from ed_event_client.core.ports.driving.health_port import GetHealthPort
from ed_event_client.core.use_cases.check_health import CheckHealthUseCase
from ed_event_client.core.use_cases.event_bus import ProcessEventBusUseCase


class Container:
    """Dependency injection container and composition root.

    Wires concrete adapters to use cases and enforces interface contracts.
    """

    def __init__(self, service_name: str = "health-service") -> None:
        self.service_name = service_name

    def build_system_probe(self) -> SystemProbePort:
        """Instantiates concrete driven adapter."""
        adapter = OsSystemProbeAdapter()
        assert isinstance(adapter, SystemProbePort), "Adapter must satisfy SystemProbePort"
        return adapter

    def build_health_use_case(self) -> GetHealthPort:
        """Instantiates use case interactor with injected driven adapter."""
        probe = self.build_system_probe()
        use_case = CheckHealthUseCase(probe=probe, service_name=self.service_name)
        assert isinstance(use_case, GetHealthPort), "Use case must satisfy GetHealthPort"
        return use_case

    def build_cli_health_adapter(self) -> CliHealthAdapter:
        """Instantiates driving adapter with injected use case."""
        use_case = self.build_health_use_case()
        return CliHealthAdapter(health_service=use_case)

    def build_telemetry_stream(
        self,
        config: StreamConfig | None = None,
        *,
        raw_stream: RawFrameStreamProtocol | None = None,
    ) -> TelemetryStreamPort:
        """Instantiates driven telemetry stream adapter backed by ed-client-core."""
        adapter = ClientCoreStreamAdapter(config=config, raw_stream=raw_stream)
        assert isinstance(adapter, TelemetryStreamPort), "Adapter must satisfy TelemetryStreamPort"
        return adapter

    def build_event_bus(
        self,
        *,
        dedup_max_size: int = 10_000,
        max_concurrent_tasks: int = 1_024,
        callback_timeout: float | None = None,
    ) -> EventBusPort:
        """Instantiates pure asynchronous Event Bus use case."""
        bus = ProcessEventBusUseCase(
            dedup_max_size=dedup_max_size,
            max_concurrent_tasks=max_concurrent_tasks,
            callback_timeout=callback_timeout,
        )
        assert isinstance(bus, EventBusPort), "Use case must satisfy EventBusPort"
        return bus

    def build_elite_event_client(
        self,
        config: StreamConfig | None = None,
        *,
        dedup_max_size: int = 10_000,
        max_concurrent_tasks: int = 1_024,
        callback_timeout: float | None = None,
        raw_stream: RawFrameStreamProtocol | None = None,
    ) -> EliteEventClient:
        """Instantiates fully wired EliteEventClient driving facade."""
        bus = self.build_event_bus(
            dedup_max_size=dedup_max_size,
            max_concurrent_tasks=max_concurrent_tasks,
            callback_timeout=callback_timeout,
        )
        stream = self.build_telemetry_stream(config=config, raw_stream=raw_stream)
        return EliteEventClient(event_bus=bus, telemetry_stream=stream)


def create_event_client(
    config: StreamConfig | None = None,
    *,
    dedup_max_size: int = 10_000,
    max_concurrent_tasks: int = 1_024,
    callback_timeout: float | None = None,
    raw_stream: RawFrameStreamProtocol | None = None,
) -> EliteEventClient:
    """Convenience Composition Root factory returning a wired EliteEventClient."""
    return Container().build_elite_event_client(
        config=config,
        dedup_max_size=dedup_max_size,
        max_concurrent_tasks=max_concurrent_tasks,
        callback_timeout=callback_timeout,
        raw_stream=raw_stream,
    )
