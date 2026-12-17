# Шар доступу до даних для замовлень і платежів (без бізнес-правил).
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.models import Order, Payment


class OrderRepository:
    def __init__(self, session: Session):
        self.session = session

    # single entity
    def get_for_update(self, order_id: int) -> Order | None:
        """SELECT ... FOR UPDATE: pessimistic row lock held until commit/rollback.

        populate_existing makes sure we see the freshly committed row and not a
        stale copy from the session's identity map.
        """
        stmt = (
            select(Order)
            .where(Order.order_id == order_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return self.session.scalars(stmt).first()

    def add(self, order: Order) -> None:
        self.session.add(order)

    def add_payment(self, payment: Payment) -> None:
        self.session.add(payment)

    def delete(self, order: Order) -> None:
        self.session.delete(order)

    def update_payment_status(
        self,
        order_id: int,
        from_status: str,
        to_status: str,
        paid_at: datetime | None = None,
    ) -> None:
        values: dict = {"status": to_status}
        if paid_at is not None:
            values["paid_at"] = paid_at
        self.session.execute(
            update(Payment)
            .where(Payment.order_id == order_id, Payment.status == from_status)
            .values(**values)
        )
