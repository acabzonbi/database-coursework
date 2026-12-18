# Для тестування обмежень на рівні бази даних: PK/FK/UNIQUE/CHECK та поведінки ON DELETE.

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from src.models import Car, Client, Driver, Order, Payment
from src.services.order_service import OrderService
from tests.helpers import create_order, seed_basic


def _expect_integrity_error(session, obj_or_stmt):
    with pytest.raises(IntegrityError):
        if hasattr(obj_or_stmt, "__table__"):
            session.add(obj_or_stmt)
            session.flush()
        else:
            session.execute(obj_or_stmt)
    session.rollback()


def test_unique_plate_number(session):
    driver, car, _ = seed_basic(session)
    _expect_integrity_error(session, Car(driver_id=driver.driver_id, brand="X", model="Y",
                                         plate_number=car.plate_number, color="red"))


def test_unique_client_email_and_phone(session):
    _, _, client = seed_basic(session)
    _expect_integrity_error(session, Client(full_name="Dup", phone="+380999999999", email=client.email))
    _expect_integrity_error(session, Client(full_name="Dup", phone=client.phone, email="new@example.com"))


def test_check_driver_rating_range(session):
    _expect_integrity_error(session, Driver(full_name="Bad", phone="+380111", license_number="L1", rating=5.5))


def test_check_plate_length(session):
    driver, _, _ = seed_basic(session)
    _expect_integrity_error(session, Car(driver_id=driver.driver_id, brand="X", model="Y",
                                         plate_number="AB1", color="red"))


def test_check_order_status_and_price(session):
    _, car, client = seed_basic(session)
    base = dict(client_id=client.client_id, car_id=car.car_id, pickup_address="A", dropoff_address="B")
    _expect_integrity_error(session, Order(status="teleported", price=10, **base))
    _expect_integrity_error(session, Order(status="pending", price=-1, **base))


def test_foreign_key_rejects_unknown_references(session):
    _, car, _ = seed_basic(session)
    _expect_integrity_error(session, Order(client_id=999, car_id=car.car_id, pickup_address="A",
                                           dropoff_address="B", price=1))
    _expect_integrity_error(session, Payment(order_id=999, amount=1, method="cash"))


def test_restrict_blocks_deleting_client_or_car_with_orders(session):
    _, car, client = seed_basic(session)
    create_order(OrderService(session), client, car)
    _expect_integrity_error(session, delete(Client).where(Client.client_id == client.client_id))
    _expect_integrity_error(session, delete(Car).where(Car.car_id == car.car_id))


def test_cascade_deleting_driver_removes_cars(session):
    driver, car, _ = seed_basic(session)
    car_id = car.car_id
    session.delete(driver)
    session.commit()
    assert session.scalars(select(Car).where(Car.car_id == car_id)).first() is None
