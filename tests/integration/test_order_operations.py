from decimal import Decimal

import pytest
from sqlalchemy import select

from src.exceptions import (
    ConcurrentUpdateError, ConflictError, InvalidTransitionError, NotFoundError, ValidationError,
)
from src.models import Order, Payment
from src.repositories import OrderRepository
from src.services.order_service import OrderService
from tests.helpers import advance, create_order, seed_basic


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


# ======================= 2. UPDATE =======================
def test_update_full_lifecycle_updates_related_payment(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car, "200.00")["order"]["order_id"]

    assert svc.update_order_status(order_id, "accepted", expected_current_status="pending")["status"] == "accepted"
    assert svc.update_order_status(order_id, "in_progress")["status"] == "in_progress"
    done = svc.update_order_status(order_id, "completed", expected_current_status="in_progress")

    assert done["status"] == "completed"
    assert done["completed_at"] is not None
    assert [p["status"] for p in done["payments"]] == ["completed"]
    assert done["payments"][0]["paid_at"] is not None


def test_update_rejects_skipping_states(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]

    with pytest.raises(InvalidTransitionError, match="from 'pending' to 'completed'"):
        svc.update_order_status(order_id, "completed")
    session.expire_all()
    assert session.get(Order, order_id).status == "pending"


@pytest.mark.parametrize("terminal, path", [
    ("completed", ("accepted", "in_progress", "completed")),
    ("cancelled", ("cancelled",)),
])
def test_update_rejects_changes_to_terminal_status(session, terminal, path):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]
    advance(svc, order_id, *path)

    with pytest.raises(InvalidTransitionError, match="terminal"):
        svc.update_order_status(order_id, "accepted")
    session.expire_all()
    assert session.get(Order, order_id).status == terminal


def test_update_optimistic_check_detects_changed_status(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]

    with pytest.raises(ConcurrentUpdateError, match="concurrent update"):
        svc.update_order_status(order_id, "accepted", expected_current_status="in_progress")


def test_update_unknown_order(session):
    with pytest.raises(NotFoundError):
        OrderService(session).update_order_status(12345, "accepted")


def test_update_invalid_status_value(session):
    with pytest.raises(ValidationError, match="Invalid status"):
        OrderService(session).update_order_status(1, "teleported")


def test_cancel_marks_pending_payment_as_failed(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]

    result = svc.update_order_status(order_id, "cancelled")
    assert result["status"] == "cancelled"
    assert [p["status"] for p in result["payments"]] == ["failed"]


def test_cancel_refunds_already_paid_payment(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]
    session.query(Payment).filter_by(order_id=order_id).update({"status": "completed"})
    session.commit()

    result = svc.update_order_status(order_id, "cancelled")
    assert [p["status"] for p in result["payments"]] == ["refunded"]


def test_update_rolls_back_when_payment_sync_fails(session, session_factory, monkeypatch):
    """Status change is flushed before payments are updated; if the payment
    update blows up, the status change must not survive."""
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]

    def boom(*args, **kwargs):
        raise RuntimeError("payment gateway down")

    monkeypatch.setattr(OrderRepository, "update_payment_status", boom)
    with pytest.raises(RuntimeError, match="gateway"):
        svc.update_order_status(order_id, "cancelled")

    fresh = session_factory()  # independent connection: only committed data is visible
    try:
        assert fresh.get(Order, order_id).status == "pending"
        assert fresh.scalars(select(Payment)).one().status == "pending"
    finally:
        fresh.close()


# ======================= 3. DELETE =======================
def test_delete_cancelled_order_cascades_to_payments(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]
    svc.update_order_status(order_id, "cancelled")

    assert svc.delete_cancelled_order(order_id) is True
    session.expire_all()
    assert session.get(Order, order_id) is None
    assert session.query(Payment).filter_by(order_id=order_id).count() == 0


def test_delete_non_cancelled_order_is_rejected(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    order_id = create_order(svc, client, car)["order"]["order_id"]

    with pytest.raises(ConflictError, match="Only cancelled"):
        svc.delete_cancelled_order(order_id)
    session.expire_all()
    assert session.get(Order, order_id) is not None
    assert session.query(Payment).filter_by(order_id=order_id).count() == 1


def test_delete_unknown_order(session):
    with pytest.raises(NotFoundError):
        OrderService(session).delete_cancelled_order(777)


# ======================= 4. SIMPLE SELECTs =======================
def test_get_orders_by_status_filters_sorts_and_paginates(session):
    _, car, client = seed_basic(session)
    svc = OrderService(session)
    ids = [create_order(svc, client, car, price)["order"]["order_id"] for price in ("10", "20", "30")]
    svc.update_order_status(ids[0], "accepted")  # one order is no longer pending

    page1 = svc.get_orders_by_status("pending", limit=1, offset=0)
    page2 = svc.get_orders_by_status("pending", limit=1, offset=1)
    everything = svc.get_orders_by_status("pending")

    assert [o["order_id"] for o in everything] == [ids[2], ids[1]]  # newest first
    assert [o["order_id"] for o in page1] == [ids[2]]
    assert [o["order_id"] for o in page2] == [ids[1]]
    assert svc.get_orders_by_status("pending", limit=1, offset=5) == []
    assert all(o["status"] == "pending" for o in everything)


def test_get_orders_by_status_validates_arguments(session):
    svc = OrderService(session)
    with pytest.raises(ValidationError):
        svc.get_orders_by_status("pending", limit=0)
    with pytest.raises(ValidationError):
        svc.get_orders_by_status("pending", offset=-1)
    with pytest.raises(ValidationError):
        svc.get_orders_by_status("nonsense")


def test_get_client_orders_with_driver(session):
    driver, car, client = seed_basic(session)
    _, other_car, other_client = seed_basic(session, "2")
    svc = OrderService(session)
    create_order(svc, client, car, "90.00")
    create_order(svc, other_client, other_car, "10.00")

    rows = svc.get_client_orders_with_driver(client.client_id)
    assert len(rows) == 1  # only this client's order
    assert rows[0]["driver_name"] == driver.full_name
    assert "Toyota Corolla" in rows[0]["car"]
    assert rows[0]["price"] == 90.0


def test_get_client_orders_for_client_without_orders(session):
    _, _, client = seed_basic(session)
    assert OrderService(session).get_client_orders_with_driver(client.client_id) == []


# ======================= 5. ANALYTICS =======================
def _revenue_fixture(session):
    d1, c1, client = seed_basic(session, "1")
    d2, c2, _ = seed_basic(session, "2")
    svc = OrderService(session)
    for price in ("100", "200"):                      # driver 1: two completed
        oid = create_order(svc, client, c1, price)["order"]["order_id"]
        advance(svc, oid, "accepted", "in_progress", "completed")
    oid = create_order(svc, client, c2, "50")["order"]["order_id"]   # driver 2: one completed
    advance(svc, oid, "accepted", "in_progress", "completed")
    create_order(svc, client, c1, "999")              # pending -> must be ignored
    oid = create_order(svc, client, c2, "888")["order"]["order_id"]  # cancelled -> ignored
    svc.update_order_status(oid, "cancelled")
    return svc, d1, d2


def test_driver_revenue_report_aggregates_only_completed_orders(session):
    svc, d1, d2 = _revenue_fixture(session)
    report = svc.get_driver_revenue_report(min_orders=1)

    assert [r["driver_id"] for r in report] == [d1.driver_id, d2.driver_id]  # by revenue desc
    assert report[0]["completed_orders"] == 2
    assert report[0]["total_revenue"] == 300.0
    assert report[0]["avg_order_price"] == 150.0
    assert report[1]["total_revenue"] == 50.0


def test_driver_revenue_report_having_filters_drivers(session):
    svc, d1, _ = _revenue_fixture(session)
    report = svc.get_driver_revenue_report(min_orders=2)
    assert [r["driver_id"] for r in report] == [d1.driver_id]


def test_driver_revenue_report_empty_and_invalid_input(session):
    svc = OrderService(session)
    assert svc.get_driver_revenue_report() == []
    with pytest.raises(ValidationError):
        svc.get_driver_revenue_report(min_orders=0)
