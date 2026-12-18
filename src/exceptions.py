"""Помилки рівня предметної області, що виникають у шарі сервісів."""


class ServiceError(Exception):
    """Базовий клас для всіх помилок бізнес-логіки."""


class ValidationError(ServiceError):
    """Вхідні дані некоректні (перевіряються до звернення до бази даних)."""


class NotFoundError(ServiceError):
    """Вказана сутність не існує."""


class ConflictError(ServiceError):
    """Операція конфліктує з поточним станом або порушує обмеження бази даних."""


class InvalidTransitionError(ConflictError):
    """Зміна статусу замовлення не дозволена."""


class ConcurrentUpdateError(ConflictError):
    """Інший користувач змінив сутність після того, як її востаннє читав викликач."""
