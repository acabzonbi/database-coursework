#  Невеликий CLI для перевірки сервісного шару.
#
#  python -m src.main demo                 # створення -> оновлення -> перегляд звіту
#  python -m src.main orders --status pending [--limit 20 --offset 0]
#  python -m src.main report [--min-orders 1]

import argparse
import json
from decimal import Decimal

from sqlalchemy import select

from src.database import get_session
from src.exceptions import ServiceError
from src.models import Car, Client
from src.services.order_service import OrderService


def _show(title: str, data) -> None:
    print(f"\n== {title}")
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def demo(svc: OrderService) -> None:
    session = svc.session
    client = session.scalars(select(Client).order_by(Client.client_id)).first()
    car = session.scalars(select(Car).order_by(Car.car_id)).first()
    if client is None or car is None:
        raise SystemExit("No demo data. Run: python -m src.init_db")

    created = svc.create_order_with_payment(
        client.client_id, car.car_id, "Kyiv, Independence Square", "Kyiv, Zhuliany Airport",
        Decimal("275.50"), "card",
    )
    _show("Created order + payment", created)
    order_id = created["order"]["order_id"]

    previous = "pending"
    for status in ("accepted", "in_progress", "completed"):
        _show(f"Status {previous} -> {status}",
              svc.update_order_status(order_id, status, expected_current_status=previous))
        previous = status

    try:
        svc.update_order_status(order_id, "pending")
    except ServiceError as exc:
        print(f"\n== Expected error: {exc}")

    _show("Client orders with driver", svc.get_client_orders_with_driver(client.client_id))
    _show("Driver revenue report", svc.get_driver_revenue_report())


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m src.main")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    p_orders = sub.add_parser("orders")
    p_orders.add_argument("--status", required=True)
    p_orders.add_argument("--limit", type=int, default=20)
    p_orders.add_argument("--offset", type=int, default=0)
    p_report = sub.add_parser("report")
    p_report.add_argument("--min-orders", type=int, default=1)
    args = parser.parse_args()

    session = get_session()
    svc = OrderService(session)
    try:
        if args.command == "demo":
            demo(svc)
        elif args.command == "orders":
            _show("Orders", svc.get_orders_by_status(args.status, args.limit, args.offset))
        else:
            _show("Driver revenue report", svc.get_driver_revenue_report(args.min_orders))
    except ServiceError as exc:
        raise SystemExit(f"Error: {exc}")
    finally:
        session.close()


if __name__ == "__main__":
    main()
