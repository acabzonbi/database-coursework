# Спільні помічники для інтеграційних тестів.
from decimal import Decimal

from src.models import Car, Client, Driver
from src.services.order_service import OrderService


def seed_basic(session, suffix: str = "1"):
    """Insert one driver, one car, one client. `suffix` keeps unique fields distinct."""
    driver = Driver(full_name=f"Test Driver {suffix}", phone=f"+38050000000{suffix}",
                    license_number=f"TEST00{suffix}", rating=4.7)
    session.add(driver)
    session.flush()
    car = Car(driver_id=driver.driver_id, brand="Toyota", model="Corolla",
              plate_number=f"TE123{suffix}ST", color="blue")
    client = Client(full_name=f"Test Client {suffix}", phone=f"+38067000000{suffix}",
                    email=f"test{suffix}@example.com")
    session.add_all([car, client])
    session.commit()
    return driver, car, client


def create_order(service: OrderService, client, car, price="100.00", method="card"):
    return service.create_order_with_payment(
        client_id=client.client_id, car_id=car.car_id, pickup_address="Street 1",
        dropoff_address="Street 2", price=Decimal(price), payment_method=method,
    )


def advance(service: OrderService, order_id: int, *statuses: str):
    """Move an order through the given statuses (must follow the state machine)."""
    result = None
    for status in statuses:
        result = service.update_order_status(order_id, status)
    return result
