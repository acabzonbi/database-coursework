from decimal import Decimal

from src.exceptions import InvalidTransitionError, ValidationError

ORDER_STATUSES = ("pending", "accepted", "in_progress", "completed", "cancelled")
PAYMENT_METHODS = ("cash", "card", "online")

# Order life cycle: completed and cancelled are terminal states.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"accepted", "cancelled"},
    "accepted": {"in_progress", "cancelled"},
    "in_progress": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
}

MAX_ADDRESS_LENGTH = 255
MAX_PRICE = Decimal("99999999.99")  # NUMERIC(10, 2)
MAX_PAGE_SIZE = 100


def validate_address(value: str, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required")
    if len(value) > MAX_ADDRESS_LENGTH:
        raise ValidationError(f"{field_name} is too long (max {MAX_ADDRESS_LENGTH} characters)")


def validate_price(price: Decimal) -> None:
    if not isinstance(price, Decimal) or not price.is_finite():
        raise ValidationError("Price must be a finite Decimal")
    if price < 0:
        raise ValidationError("Price cannot be negative")
    if price > MAX_PRICE:
        raise ValidationError(f"Price cannot exceed {MAX_PRICE}")
    if price.as_tuple().exponent < -2:
        raise ValidationError("Price cannot have more than 2 decimal places")


def validate_payment_method(method: str) -> None:
    if method not in PAYMENT_METHODS:
        raise ValidationError(f"Invalid payment method: {method!r}")


def validate_order_input(pickup: str, dropoff: str, price: Decimal, payment_method: str) -> None:
    validate_address(pickup, "Pickup address")
    validate_address(dropoff, "Dropoff address")
    validate_price(price)
    validate_payment_method(payment_method)


def validate_status(status: str) -> None:
    if status not in ORDER_STATUSES:
        raise ValidationError(f"Invalid status: {status!r}")


def validate_transition(current: str, new: str) -> None:
    """Raise if an order cannot move from `current` to `new`."""
    allowed = ALLOWED_TRANSITIONS.get(current, set())
    if new not in allowed:
        options = ", ".join(sorted(allowed)) or "none (terminal status)"
        raise InvalidTransitionError(
            f"Cannot change order status from '{current}' to '{new}' (allowed: {options})"
        )


def validate_pagination(limit: int, offset: int) -> None:
    if not isinstance(limit, int) or not 1 <= limit <= MAX_PAGE_SIZE:
        raise ValidationError(f"limit must be between 1 and {MAX_PAGE_SIZE}")
    if not isinstance(offset, int) or offset < 0:
        raise ValidationError("offset must be >= 0")
