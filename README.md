# Taxi Coursework - бекенд сервісу виклику таксі

### Юнцов Олександр ІМ-о51, індивідуальний проект.

Бекенд, що демонструє проєктування бази даних, транзакційні операції, керування паралельним доступом і SQL-запити для предметної області таксі / виклику поїздок.

Предметна область: клієнти створюють замовлення на поїздки, які виконуються автомобілями, що належать водіям, кожне замовлення має платежі. Замовлення проходить життєвий цикл (`pending - accepted - in_progress - completed` або `cancelled`), а його платежі змінюються відповідно.


## Технологічний стек

| Компонент        | Вибір                                          |
|------------------|------------------------------------------------|
| Мова             | Python 3.12                                    |
| ORM              | SQLAlchemy 2.x (+ psycopg2)                    |
| База даних       | PostgreSQL 16                                  |
| Міграції         | Звичайні SQL-файли                             |
| Контейнери       | Docker Compose                                 |
| Тести            | pytest, pytest-cov                             |

## Встановлення

```bash
git clone <repo-url> && cd taxi_coursework
cp .env.example .env          # необов'язково: значення за замовчуванням працюють і без цього
docker compose up -d --build
```

`docker compose up` запускає PostgreSQL і контейнер застосунку. Під час запуску контейнер застосунку застосовує міграції та заповнює базу демонстраційними даними (обидва кроки ідемпотентні), а потім продовжує працювати, щоб у ньому можна було виконувати команди через `exec`.

Конфігурація зберігається у `.env` (див. `.env.example`): користувач/пароль/назва БД та `DB_PORT`. Якщо порт 5432 уже зайнятий локальним PostgreSQL, встановіть `DB_PORT=5433`.

## Запуск застосунку

```bash
docker compose exec app python -m src.main demo  # покрокова демонстрація: створення - оновлення - звіт
docker compose exec app python -m src.main orders --status pending --limit 5
docker compose exec app python -m src.main report --min-orders 2
```

Ручне застосування міграцій / заповнення даними: `docker compose exec app python -m src.init_db`.

Оновлення зі старішої версії цього проєкту: наявна база даних (таблиці, створені без історії міграцій) підхоплюється автоматично. Щоб почати повністю з чистого аркуша, скористайтеся `docker compose down -v` (ця команда видаляє том бази даних).

## Запуск тестів

Інтеграційні тести використовують окрему базу даних (`taxi_test`, яка створюється автоматично та перебудовується з `migrations/`), тому демонстраційні дані ніколи не зачіпаються.

```bash
docker compose exec app pytest    # усі тести + звіт про покриття
docker compose exec app pytest tests/unit     # лише модульні тести (БД не потрібна)
docker compose exec app pytest tests/integration/test_order_operations.py    # один файл
docker compose exec app pytest tests/integration/test_concurrency.py::test_two_simultaneous_updates_exactly_one_wins   # один тест
docker compose exec app pytest --cov=src --cov-report=html   # HTML-звіт у htmlcov/
```

З хост-системи (Python 3.12 + Postgres на `localhost:5432`): `pip install -r requirements.txt && pytest`.

## Структура проєкту

```
taxi_coursework/
├── docker-compose.yml, Dockerfile, .env.example, requirements.txt, pytest.ini, .coveragerc
├── docs/
│   ├── schema.md           # ERD, опис таблиць, проєктні рішення
│   └── queries.md          # аналітичний запит із поясненням і реальним результатом
├── migrations/             # 001 схема (таблиці, PK/FK/CHECK), 002 індекси
├── src/
│   ├── database.py         # engine і сесія
│   ├── migrate.py          # застосовує кожен migrations/*.sql один раз (таблиця schema_migrations)
│   ├── init_db.py          # міграції + ідемпотентне заповнення демоданими
│   ├── main.py             # CLI: demo / orders / report
│   ├── exceptions.py       # ValidationError, NotFoundError, ConflictError, ...
│   ├── models/             # моделі SQLAlchemy
│   ├── repositories/       # доступ до даних (запити, блокування рядків) - без бізнес-правил
│   └── services/
│       ├── validators.py   # чиста валідація + машина станів замовлення (покрита модульними тестами)
│       └── order_service.py# бізнес-логіка + транзакції
└── tests/
    ├── unit/               # валідатори, машина станів (без БД)
    └── integration/        # операції, відкат, паралельний доступ, обмеження, міграції
```

Поділ на шари: `service` (правила, транзакції) - `repository` (запити SQLAlchemy) - `models`.

## Реалізовані операції

Усі сценарії містяться в `src/services/order_service.py`:

| Тип               | Метод                           | Що демонструє |
|-------------------|---------------------------------|---------------|
| Складне створення | `create_order_with_payment`     | валідація - перевірка існування FK - Order + Payment в одній транзакції; повний ROLLBACK за будь-якої помилки; помилки обмежень БД перетворюються на `ConflictError` |
| Оновлення         | `update_order_status`           | блокування рядка `SELECT ... FOR UPDATE` (паралельні оновлення виконуються послідовно), необов'язкова оптимістична перевірка `expected_current_status`, машина станів, каскадне оновлення пов'язаних платежів у тій самій транзакції |
| Видалення (фізичне) | `delete_cancelled_order`      | лише скасовані замовлення; платежі видаляються через `ON DELETE CASCADE` |
| Простий SELECT    | `get_orders_by_status`          | фільтр + ORDER BY + LIMIT/OFFSET (з валідацією, стабільне сортування) |
| Простий SELECT    | `get_client_orders_with_driver` | JOIN orders - cars - drivers |
| Аналітичний       | `get_driver_revenue_report`     | JOIN 3 таблиць + COUNT/SUM/AVG + GROUP BY + HAVING |

Життєвий цикл замовлення та вплив на платежі:

| Перехід | Платежі |
|---------|---------|
| `pending - accepted - in_progress` | без змін |
| `in_progress - completed` | `pending` - `completed`, встановлюється `paid_at` |
| `pending/accepted/in_progress - cancelled` | `pending` - `failed`, `completed` - `refunded` |

`completed` і `cancelled` є кінцевими станами; пропуск станів (наприклад, `pending - completed`) відхиляється.

## Приклад використання (Python)

```python
from decimal import Decimal
from src.database import get_session
from src.services.order_service import OrderService
from src.exceptions import ConflictError

session = get_session()
svc = OrderService(session)

result = svc.create_order_with_payment(
    client_id=1, car_id=1,
    pickup_address="Kyiv, Khreshchatyk 1", dropoff_address="Boryspil Airport",
    price=Decimal("250.00"), payment_method="card",
)
order_id = result["order"]["order_id"]

svc.update_order_status(order_id, "accepted", expected_current_status="pending")
try:
    svc.update_order_status(order_id, "completed")      # пропускає in_progress
except ConflictError as exc:
    print(exc)  # Cannot change order status from 'accepted' to 'completed' (allowed: cancelled, in_progress)

print(svc.get_driver_revenue_report(min_orders=1))
session.close()
```

## Основні особливості схеми бази даних

- 5 таблиць у 3НФ, PK у кожній таблиці, FK з явно заданим `ON DELETE`
- Обмеження CHECK на статус, ціну/суму, рейтинг, довжину номерного знака, спосіб оплати
- 5 індексів (стовпці FK + `orders.status`, `orders.created_at`)
- Міграції є справжнім DDL, а тести перевіряють їхню відповідність ORM-моделям

Див. `docs/schema.md` (ERD, таблиці, рішення) та `docs/queries.md` (аналітичний запит).

## Примітки

- Фізичне видалення застосовується лише до скасованих замовлень (див. компроміси в `docs/schema.md`).
- Тести очищують таблиці після кожного тесту, але тільки у виділеній тестовій базі даних.