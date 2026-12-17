# Бізнес-логіка для замовлень: транзакції, валідація, кінцевий автомат станів.

from contextlib import contextmanager
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.exceptions import ConflictError, NotFoundError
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
    """Create / update / delete / query orders. Every write is one transaction."""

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

    # ------------------------------------------------------------------
    # 1. Complex create scenario (Order + Payment in one transaction)
    # ------------------------------------------------------------------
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
