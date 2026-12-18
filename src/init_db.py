# Застосовує міграції та додає демонстраційні дані.
# Використання: python -m src.init_db

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func, select

from src.database import get_session
from src.migrate import apply_migrations
from src.models import Car, Client, Driver, Order, Payment


def seed_data() -> bool:
    session = get_session()
    try:
        if session.scalar(select(func.count()).select_from(Driver)):
            print("Seed skipped: data already present.")
            return False

        d1 = Driver(full_name="Ivan Petrenko", phone="+380501111111", license_number="AA123456", rating=4.8)
        d2 = Driver(full_name="Olena Kovalenko", phone="+380502222222", license_number="BB654321", rating=4.5)
        d3 = Driver(full_name="Petro Bondar", phone="+380503333333", license_number="CC111222", rating=4.9)
        session.add_all([d1, d2, d3])
        session.flush()

        c1 = Car(driver_id=d1.driver_id, brand="Toyota", model="Camry", plate_number="AA1234BB", color="black")
        c2 = Car(driver_id=d1.driver_id, brand="Honda", model="Civic", plate_number="AA5678CC", color="white")
        c3 = Car(driver_id=d2.driver_id, brand="Skoda", model="Octavia", plate_number="BB1111AA", color="silver")
        c4 = Car(driver_id=d3.driver_id, brand="Renault", model="Logan", plate_number="CC2222DD", color="blue")
        session.add_all([c1, c2, c3, c4])

        cl1 = Client(full_name="Andriy Shevchenko", phone="+380671111111", email="andriy@example.com")
        cl2 = Client(full_name="Maria Ivanova", phone="+380672222222", email="maria@example.com")
        cl3 = Client(full_name="Oleh Melnyk", phone="+380673333333", email="oleh@example.com")
        session.add_all([cl1, cl2, cl3])
        session.flush()

        now = datetime.now(timezone.utc)
        # (client, car, pickup, dropoff, order status, price, payment method)
        rows = [
            (cl1, c1, "Kyiv, Khreshchatyk 1", "Kyiv, Boryspil Airport", "completed", "350.00", "card"),
            (cl1, c2, "Kyiv, Podil", "Kyiv, Obolon", "completed", "180.00", "cash"),
            (cl2, c1, "Kyiv, Lukianivska", "Kyiv, Troieshchyna", "completed", "220.00", "online"),
            (cl2, c3, "Kyiv, Darnytsia", "Kyiv, Lisova", "completed", "120.00", "card"),
            (cl3, c3, "Kyiv, Teremky", "Kyiv, Vokzalna", "completed", "95.00", "cash"),
            (cl3, c3, "Kyiv, Pechersk", "Kyiv, Sviatoshyn", "in_progress", "140.00", "card"),
            (cl1, c4, "Kyiv, Osokorky", "Kyiv, Vydubychi", "cancelled", "200.00", "card"),
            (cl2, c2, "Kyiv, Rusanivka", "Kyiv, Slavutych", "pending", "130.00", "cash"),
            (cl3, c4, "Kyiv, Zoloti Vorota", "Kyiv, Lybidska", "accepted", "160.00", "online"),
        ]
        payment_status = {"completed": "completed", "cancelled": "failed"}
        for client, car, pickup, dropoff, status, price, method in rows:
            order = Order(
                client_id=client.client_id, car_id=car.car_id, pickup_address=pickup,
                dropoff_address=dropoff, status=status, price=Decimal(price),
                completed_at=now if status == "completed" else None,
            )
            session.add(order)
            session.flush()
            p_status = payment_status.get(status, "pending")
            session.add(Payment(
                order_id=order.order_id, amount=Decimal(price), method=method, status=p_status,
                paid_at=now if p_status == "completed" else None,
            ))

        session.commit()
        print("Sample data seeded.")
        return True
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    applied = apply_migrations()
    print("Applied migrations:", ", ".join(applied) if applied else "none (up to date)")
    seed_data()
