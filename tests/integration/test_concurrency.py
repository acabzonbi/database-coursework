# Тести стану гонки: блокування рядка (SELECT ... FOR UPDATE) має послідовно обробляти операції запису.
import threading
import time

from sqlalchemy import select, update

from src.exceptions import ConcurrentUpdateError
from src.models import Order
from src.services.order_service import OrderService
from tests.helpers import create_order, seed_basic


def _run_in_thread(session_factory, order_id, new_status, expected, results, key):
    s = session_factory()
    try:
        results[key] = OrderService(s).update_order_status(
            order_id, new_status, expected_current_status=expected)
    except Exception as exc:  # collected and asserted in the main thread
        results[key] = exc
    finally:
        s.close()


def test_update_waits_for_row_lock_and_then_sees_fresh_state(session, session_factory):
    _, car, client = seed_basic(session)
    order_id = create_order(OrderService(session), client, car)["order"]["order_id"]
    session.commit()

    holder = session_factory()
    holder.execute(select(Order).where(Order.order_id == order_id).with_for_update())  # lock row

    results: dict = {}
    t = threading.Thread(
        target=_run_in_thread, args=(session_factory, order_id, "accepted", "pending", results, "late"))
    t.start()
    time.sleep(0.5)
    assert t.is_alive(), "second update must block while the row is locked"

    holder.execute(update(Order).where(Order.order_id == order_id).values(status="cancelled"))
    holder.commit()  # releases the lock
    t.join(timeout=5)
    holder.close()

    assert isinstance(results["late"], ConcurrentUpdateError)  # it saw 'cancelled', not stale 'pending'
    session.expire_all()
    assert session.get(Order, order_id).status == "cancelled"  # no lost update


def test_two_simultaneous_updates_exactly_one_wins(session, session_factory):
    _, car, client = seed_basic(session)
    order_id = create_order(OrderService(session), client, car)["order"]["order_id"]
    session.commit()

    results: dict = {}
    threads = [
        threading.Thread(target=_run_in_thread,
                         args=(session_factory, order_id, status, "pending", results, status))
        for status in ("accepted", "cancelled")
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    winners = [k for k, v in results.items() if isinstance(v, dict)]
    losers = [v for v in results.values() if isinstance(v, ConcurrentUpdateError)]
    assert len(winners) == 1 and len(losers) == 1
    session.expire_all()
    assert session.get(Order, order_id).status == winners[0]
