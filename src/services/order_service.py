# Бізнес-логіка замовлень: транзакції, валідація та кінцевий автомат станів
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.exceptions import ConcurrentUpdateError, ConflictError, NotFoundError, ValidationError
from src.models import Order, Payment
from src.repositories import CarRepository, ClientRepository, OrderRepository
from src.services import validators


def _order_dict(order: Order) -> dict[str, Any]:
    return {
        "order_id": order.order_id,
        "client_id": order.client_id,
        "car_id": order.car_id,
        "pickup_address": order.pickup_address,
        "dropoff_address": order.dropoff_address,
        "status": order.status,
        "price": float(order.price),
        "created_at": order.created_at.isoformat() if order.created_at else None,
        "completed_at": order.completed_at.isoformat() if order.completed_at else None,
    }


def _payment_dict(payment: Payment) -> dict[str, Any]:
    return {
        "payment_id": payment.payment_id,
        "order_id": payment.order_id,
        "amount": float(payment.amount),
        "method": payment.method,
        "status": payment.status,
        "paid_at": payment.paid_at.isoformat() if payment.paid_at else None,
    }


class OrderService:
#   Створення / оновлення / видалення / запити замовлень. Кожен запис - одна транзакція.

    def __init__(self, session: Session):
        self.session = session
        self.orders = OrderRepository(session)
        self.clients = ClientRepository(session)
        self.cars = CarRepository(session)

    @contextmanager
    def _transaction(self):
        """Commit on success; ROLLBACK on any error (this also releases row locks).

        Database constraint violations (FK, UNIQUE, CHECK) are translated
        into ConflictError so callers never see raw driver errors.
        """
        try:
            yield
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError(f"Database constraint violated: {exc.orig}") from exc
        except Exception:
            self.session.rollback()
            raise

    # 1. Complex create scenario (Order + Payment in one transaction)
    def create_order_with_payment(
        self,
        client_id: int,
        car_id: int,
        pickup_address: str,
        dropoff_address: str,
        price: Decimal,
        payment_method: str,
    ) -> dict[str, Any]:
        """Validate input, check FK targets, insert Order + Payment atomically.

        Any failure (validation, missing client/car, constraint violation)
        rolls back everything - no order without payment is ever left behind.
        """
        validators.validate_order_input(pickup_address, dropoff_address, price, payment_method)

        with self._transaction():
            if self.clients.get(client_id) is None:
                raise NotFoundError(f"Client {client_id} not found")
            if self.cars.get(car_id) is None:
                raise NotFoundError(f"Car {car_id} not found")

            order = Order(
                client_id=client_id,
                car_id=car_id,
                pickup_address=pickup_address,
                dropoff_address=dropoff_address,
                status="pending",
                price=price,
            )
            self.orders.add(order)
            self.session.flush()  # get order_id

            payment = Payment(
                order_id=order.order_id,
                amount=price,
                method=payment_method,
                status="pending",
            )
            self.orders.add_payment(payment)
            self.session.flush()

        return {"order": _order_dict(order), "payment": _payment_dict(payment)}

    # 2. Update scenario (pessimistic lock + optimistic expected status)
    def update_order_status(
        self,
        order_id: int,
        new_status: str,
        expected_current_status: str | None = None,
    ) -> dict[str, Any]:
        validators.validate_status(new_status)
        if expected_current_status is not None:
            validators.validate_status(expected_current_status)

        with self._transaction():
            order = self.orders.get_for_update(order_id)
            if order is None:
                raise NotFoundError(f"Order {order_id} not found")

            if expected_current_status is not None and order.status != expected_current_status:
                raise ConcurrentUpdateError(
                    f"Order status is '{order.status}', expected '{expected_current_status}' "
                    "(concurrent update)"
                )
            validators.validate_transition(order.status, new_status)

            now = datetime.now(timezone.utc)
            order.status = new_status
            if new_status == "completed":
                order.completed_at = now
            self.session.flush()

            self._settle_payments(order.order_id, new_status, now)

        return {
            "order_id": order.order_id,
            "status": order.status,
            "completed_at": order.completed_at.isoformat() if order.completed_at else None,
            "payments": [
                {"payment_id": p.payment_id, "status": p.status,
                 "paid_at": p.paid_at.isoformat() if p.paid_at else None}
                for p in order.payments
            ],
        }

    def _settle_payments(self, order_id: int, new_status: str, now: datetime) -> None:
        """Cascade an order status change to its payments."""
        if new_status == "completed":
            self.orders.update_payment_status(order_id, "pending", "completed", paid_at=now)
        elif new_status == "cancelled":
            self.orders.update_payment_status(order_id, "pending", "failed")
            self.orders.update_payment_status(order_id, "completed", "refunded")

    # 3. Delete scenario (hard delete of a cancelled order)
    def delete_cancelled_order(self, order_id: int) -> bool:
        """Hard-delete a cancelled order; its payments go via ON DELETE CASCADE."""
        with self._transaction():
            order = self.orders.get_for_update(order_id)
            if order is None:
                raise NotFoundError(f"Order {order_id} not found")
            if order.status != "cancelled":
                raise ConflictError("Only cancelled orders can be deleted")
            self.orders.delete(order)
        return True

    # 4. Simple SELECT queries
    def get_orders_by_status(self, status: str, limit: int = 20, offset: int = 0) -> list[dict]:
        """Filter + ORDER BY + LIMIT/OFFSET."""
        validators.validate_status(status)
        validators.validate_pagination(limit, offset)
        return [_order_dict(o) for o in self.orders.find_by_status(status, limit, offset)]

    def get_client_orders_with_driver(self, client_id: int) -> list[dict]:
        """JOIN orders -> cars -> drivers for one client."""
        return [
            {
                "order_id": order.order_id,
                "status": order.status,
                "price": float(order.price),
                "pickup": order.pickup_address,
                "dropoff": order.dropoff_address,
                "car": f"{car.brand} {car.model} ({car.plate_number})",
                "driver_name": driver.full_name,
                "driver_rating": driver.rating,
            }
            for order, car, driver in self.orders.find_by_client_with_driver(client_id)
        ]

    # 5. Analytical query
    def get_driver_revenue_report(self, min_orders: int = 1) -> list[dict]:
        """Revenue per driver: JOIN of 3 tables (drivers, cars, orders) +
        COUNT/SUM/AVG + GROUP BY + HAVING (drivers with >= min_orders completed orders).
        """
        if not isinstance(min_orders, int) or min_orders < 1:
            raise ValidationError("min_orders must be >= 1")
        return [
            {
                "driver_id": r.driver_id,
                "full_name": r.full_name,
                "rating": r.rating,
                "completed_orders": r.completed_orders,
                "total_revenue": float(r.total_revenue) if r.total_revenue else 0.0,
                "avg_order_price": round(float(r.avg_order_price), 2) if r.avg_order_price else 0.0,
            }
            for r in self.orders.driver_revenue(min_orders)
        ]
