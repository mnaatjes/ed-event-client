"""ed-event-client: Asynchronous, typed, content-based Pub/Sub event client."""

import logging

from ed_client_core import FileDeltaEvent as FileDeltaEvent
from ed_client_core import GameProcessEvent as GameProcessEvent
from ed_client_core import StreamConfig as StreamConfig
from ed_client_core import StreamConnectedEvent as StreamConnectedEvent
from ed_client_core import TelemetryAuditEvent as TelemetryAuditEvent

from ed_event_client.adapters.driving.elite_event_client import (
    EliteEventClient as EliteEventClient,
)
from ed_event_client.bootstrap.container import create_event_client as create_event_client
from ed_event_client.core.domain.exceptions import (
    EventBusClosedError as EventBusClosedError,
)
from ed_event_client.core.domain.exceptions import (
    EventBusError as EventBusError,
)
from ed_event_client.core.domain.exceptions import (
    InvalidSubscriptionError as InvalidSubscriptionError,
)
from ed_event_client.core.domain.subscription import (
    SubscriptionHandle as SubscriptionHandle,
)

logging.getLogger(__name__).addHandler(logging.NullHandler())

__version__ = "0.1.1"

__all__ = [
    "EliteEventClient",
    "EventBusClosedError",
    "EventBusError",
    "FileDeltaEvent",
    "GameProcessEvent",
    "InvalidSubscriptionError",
    "StreamConfig",
    "StreamConnectedEvent",
    "SubscriptionHandle",
    "TelemetryAuditEvent",
    "__version__",
    "create_event_client",
]
