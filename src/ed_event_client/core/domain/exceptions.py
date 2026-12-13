"""Pure domain exception hierarchy for business rule violations."""

from __future__ import annotations


class DomainError(Exception):
    """Base domain exception. All domain errors must inherit from this root."""


class DomainValidationError(DomainError):
    """Raised when an entity or value object fails invariant self-validation."""


class HealthCheckFailedError(DomainError):
    """Raised when an assertive operational health check fails."""


class EventBusError(DomainError):
    """Base exception for all Event Bus domain and lifecycle errors."""


class EventBusClosedError(EventBusError, DomainError):
    """Raised when subscribe, wait_for, or publish is invoked after close()."""


class InvalidSubscriptionError(EventBusError, DomainError, TypeError):
    """Raised when registering an invalid event type, sync callback, or async predicate."""
