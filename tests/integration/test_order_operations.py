from decimal import Decimal

import pytest
from sqlalchemy import select

from src.exceptions import ConflictError, NotFoundError, ValidationError
from src.models import Order, Payment
from src.services.order_service import OrderService
from tests.helpers import create_order, seed_basic


def _count(session, model):
    session.expire_all()
    return len(session.scalars(select(model)).all())


# ======================= 1. CREATE =======================
def test_create_order_with_payment(session):
    _, car, client = seed_basic(session)
    result = OrderService(session).create_order_with_payment(
        client.client_id, car.car_id, "Street 1", "Street 2", Decimal("150.00"), "card")

    assert result["order"]["order_id"] is not None
    assert result["order"]["status"] == "pending"
    assert result["order"]["price"] == 150.0
    assert result["order"]["created_at"] is not None
    assert result["payment"]["order_id"] == result["order"]["order_id"]
    assert result["payment"]["amount"] == 150.0
    assert result["payment"]["method"] == "card"
    assert result["payment"]["status"] == "pending"

    order = session.get(Order, result["order"]["order_id"])
    assert len(order.payments) == 1


def test_create_order_unknown_client(session):
    _, car, _ = seed_basic(session)
    with pytest.raises(NotFoundError, match="Client 9999 not found"):
        OrderService(session).create_order_with_payment(
            9999, car.car_id, "A", "B", Decimal("100"), "cash")
    assert _count(session, Order) == 0 and _count(session, Payment) == 0


def test_create_order_unknown_car(session):
    _, _, client = seed_basic(session)
    with pytest.raises(NotFoundError, match="Car 9999 not found"):
        OrderService(session).create_order_with_payment(
            client.client_id, 9999, "A", "B", Decimal("100"), "cash")
    assert _count(session, Order) == 0


@pytest.mark.parametrize("kwargs, message", [
    ({"pickup_address": ""}, "Pickup address is required"),
    ({"dropoff_address": "   "}, "Dropoff address is required"),
    ({"price": Decimal("-10")}, "Price cannot be negative"),
    ({"price": Decimal("10.999")}, "2 decimal places"),
    ({"payment_method": "bitcoin"}, "Invalid payment method"),
])
def test_create_order_validation_errors_leave_no_data(session, kwargs, message):
    _, car, client = seed_basic(session)
    params = dict(client_id=client.client_id, car_id=car.car_id, pickup_address="A",
                  dropoff_address="B", price=Decimal("100"), payment_method="cash")
    params.update(kwargs)
    with pytest.raises(ValidationError, match=message):
        OrderService(session).create_order_with_payment(**params)
    assert _count(session, Order) == 0 and _count(session, Payment) == 0


def test_create_order_rolls_back_when_payment_insert_fails(session, monkeypatch):
    """The order row is already flushed when the payment violates a CHECK
    constraint; the whole transaction must be rolled back."""
    _, car, client = seed_basic(session)
    real_payment = Payment
    monkeypatch.setattr(
        "src.services.order_service.Payment",
        lambda **kw: real_payment(**{**kw, "method": "bitcoin"}),  # bypasses service validation
    )
    with pytest.raises(ConflictError, match="constraint"):
        create_order(OrderService(session), client, car)

    assert _count(session, Order) == 0
    assert _count(session, Payment) == 0
