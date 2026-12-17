"""Domain-level errors raised by the service layer."""


class ServiceError(Exception):
    """Base class for every business-logic error."""


class ValidationError(ServiceError):
    """Input data is invalid (checked before touching the database)."""


class NotFoundError(ServiceError):
    """Referenced entity does not exist."""


class ConflictError(ServiceError):
    """Operation conflicts with the current state or violates a DB constraint."""


class InvalidTransitionError(ConflictError):
    """Order status transition is not allowed."""


class ConcurrentUpdateError(ConflictError):
    """Entity was changed by someone else since the caller last read it."""
