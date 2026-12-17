"""Data-access layer for orders and payments (no business rules here)."""
from sqlalchemy.orm import Session

from src.models import Order, Payment


class OrderRepository:
    def __init__(self, session: Session):
        self.session = session

    # single entity
    def add(self, order: Order) -> None:
        self.session.add(order)

    def add_payment(self, payment: Payment) -> None:
        self.session.add(payment)
