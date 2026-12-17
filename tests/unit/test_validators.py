# Unit tests for pure business rules w/o database
from decimal import Decimal

import pytest

from src.exceptions import InvalidTransitionError, ValidationError
from src.services import validators as v


# ---- addresses
@pytest.mark.parametrize("bad", ["", "   ", None, 123])
def test_address_required(bad):
    with pytest.raises(ValidationError, match="Pickup address is required"):
        v.validate_address(bad, "Pickup address")


def test_address_too_long():
    with pytest.raises(ValidationError, match="too long"):
        v.validate_address("x" * 256, "Pickup address")
    v.validate_address("x" * 255, "Pickup address")  # boundary is allowed


# ---- price
@pytest.mark.parametrize("ok", [Decimal("0"), Decimal("0.01"), Decimal("150.50"), Decimal("99999999.99")])
def test_price_valid(ok):
    v.validate_price(ok)


@pytest.mark.parametrize("bad, message", [
    (Decimal("-0.01"), "negative"),
    (Decimal("100000000"), "exceed"),
    (Decimal("1.005"), "decimal places"),
    (Decimal("NaN"), "finite"),
    (Decimal("Infinity"), "finite"),
    (10.5, "Decimal"),
    ("10", "Decimal"),
])
def test_price_invalid(bad, message):
    with pytest.raises(ValidationError, match=message):
        v.validate_price(bad)


# ---- payment method / status
@pytest.mark.parametrize("method", v.PAYMENT_METHODS)
def test_payment_method_valid(method):
    v.validate_payment_method(method)


def test_payment_method_invalid():
    with pytest.raises(ValidationError):
        v.validate_payment_method("bitcoin")


def test_status_validation():
    for status in v.ORDER_STATUSES:
        v.validate_status(status)
    with pytest.raises(ValidationError):
        v.validate_status("done")


def test_validate_order_input_runs_all_checks():
    v.validate_order_input("A", "B", Decimal("10"), "cash")
    with pytest.raises(ValidationError):
        v.validate_order_input("A", "", Decimal("10"), "cash")
    with pytest.raises(ValidationError):
        v.validate_order_input("A", "B", Decimal("-1"), "cash")
    with pytest.raises(ValidationError):
        v.validate_order_input("A", "B", Decimal("10"), "gold")


# ---- state machine
@pytest.mark.parametrize("current, new", [
    ("pending", "accepted"), ("pending", "cancelled"),
    ("accepted", "in_progress"), ("accepted", "cancelled"),
    ("in_progress", "completed"), ("in_progress", "cancelled"),
])
def test_allowed_transitions(current, new):
    v.validate_transition(current, new)


@pytest.mark.parametrize("current, new", [
    ("pending", "completed"), ("pending", "in_progress"), ("pending", "pending"),
    ("accepted", "pending"), ("accepted", "completed"),
    ("in_progress", "pending"), ("in_progress", "accepted"),
    ("completed", "cancelled"), ("completed", "pending"),
    ("cancelled", "accepted"), ("cancelled", "pending"),
])
def test_forbidden_transitions(current, new):
    with pytest.raises(InvalidTransitionError):
        v.validate_transition(current, new)


def test_terminal_states_have_no_exits():
    assert v.ALLOWED_TRANSITIONS["completed"] == set()
    assert v.ALLOWED_TRANSITIONS["cancelled"] == set()
    assert set(v.ALLOWED_TRANSITIONS) == set(v.ORDER_STATUSES)


# ---- pagination
@pytest.mark.parametrize("limit, offset", [(1, 0), (20, 40), (100, 0)])
def test_pagination_valid(limit, offset):
    v.validate_pagination(limit, offset)


@pytest.mark.parametrize("limit, offset", [(0, 0), (101, 0), (-5, 0), (10, -1), ("10", 0), (10, "0")])
def test_pagination_invalid(limit, offset):
    with pytest.raises(ValidationError):
        v.validate_pagination(limit, offset)
