# Тестові фікстури.

# Інтеграційні тести запускаються проти ОКРЕМОЇ бази даних (`<name>_test`, яка
# створюється за потреби та перебудовується з migrations/*.sql), тому демонстраційні
# дані у головній базі даних не змінюються. Для модульних тестів база даних не потрібна.

import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from src.database import DATABASE_URL
from src.migrate import apply_migrations


def _test_url():
    explicit = os.getenv("TEST_DATABASE_URL")
    if explicit:
        return make_url(explicit)
    return make_url(DATABASE_URL).set(database="taxi_test")


@pytest.fixture(scope="session")
def test_engine():
    url = _test_url()
    # Захисний механізм: ніколи не очищати базу, яка явно не є тестовою.
    assert url.database.endswith("_test"), f"Refusing to use non-test DB: {url.database}"

    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.execute(
            text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": url.database}
        ).scalar()
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()

    engine = create_engine(url)
    with engine.begin() as conn:  # свіжу схему створено на основі реальних міграцій
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    apply_migrations(engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def session_factory(test_engine):
    return sessionmaker(bind=test_engine)


@pytest.fixture
def session(session_factory):
    s = session_factory()
    yield s
    s.rollback()
    s.execute(text("TRUNCATE payments, orders, cars, drivers, clients RESTART IDENTITY CASCADE"))
    s.commit()
    s.close()
