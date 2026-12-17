# Складні запити

Усі наведені нижче результати отримано виконанням запитів на демонстраційних даних, створених командою `python -m src.init_db` (9 замовлень: 5 завершених, 1 виконується, 1 скасоване, 1 очікує, 1 прийняте).

## Запит 1: Звіт про дохід водіїв

**Бізнес-питання:**  
Які водії приносять найбільший дохід від завершених поїздок і яка в них середня вартість замовлення? Показати лише водіїв, які виконали щонайменше N замовлень.

**SQL (еквівалент запиту SQLAlchemy в `OrderRepository.driver_revenue`, доступного як `OrderService.get_driver_revenue_report`):**

```sql
SELECT
    d.driver_id,
    d.full_name,
    d.rating,
    COUNT(o.order_id)          AS completed_orders,
    SUM(o.price)               AS total_revenue,
    AVG(o.price)               AS avg_order_price
FROM drivers d
JOIN cars c     ON d.driver_id = c.driver_id
JOIN orders o   ON c.car_id = o.car_id
WHERE o.status = 'completed'
GROUP BY d.driver_id, d.full_name, d.rating
HAVING COUNT(o.order_id) >= :min_orders
ORDER BY total_revenue DESC;
```

**Пояснення:**
- З'єднує 3 таблиці: `drivers` → `cars` → `orders` (водій може володіти кількома автомобілями; дохід підсумовується за всіма).
- `WHERE` залишає лише завершені замовлення, тому поїздки, що очікують, виконуються або скасовані, не враховуються.
- Агрегує за допомогою `COUNT`, `SUM`, `AVG` із групуванням за атрибутами водія.
- `HAVING` відбирає водіїв за мінімальною кількістю завершених замовлень (тут потрібен саме `HAVING`, а не `WHERE`, бо фільтрація відбувається за агрегатним значенням).
- Сортування за загальним доходом за спаданням. Третій водій (Petro Bondar) має лише скасоване та прийняте замовлення, тому відсутній у звіті.

**Результат при `min_orders = 1`:**

| driver_id | full_name       | rating | completed_orders | total_revenue | avg_order_price |
|-----------|-----------------|--------|------------------|---------------|-----------------|
| 1         | Ivan Petrenko   | 4.8    | 3                | 750.00        | 250.00          |
| 2         | Olena Kovalenko | 4.5    | 2                | 215.00        | 107.50          |

**Результат при `min_orders = 3`** (HAVING відсіює Olena):

| driver_id | full_name     | rating | completed_orders | total_revenue | avg_order_price |
|-----------|---------------|--------|------------------|---------------|-----------------|
| 1         | Ivan Petrenko | 4.8    | 3                | 750.00        | 250.00          |

---

## Прості запити (для довідки)

### Замовлення за статусом (фільтр + сортування + пагінація)

Реалізовано як `OrderService.get_orders_by_status` (`limit` 1–100, `offset` >= 0; `order_id` слугує додатковим критерієм сортування, щоб сторінки були стабільними).

```sql
SELECT * FROM orders
WHERE status = :status
ORDER BY created_at DESC, order_id DESC
LIMIT :limit OFFSET :offset;
```

Результат для `status = 'pending'`:

| order_id | client_id | car_id | status  | price  |
|----------|-----------|--------|---------|--------|
| 8        | 2         | 2      | pending | 130.00 |

### Замовлення клієнта з інформацією про автомобіль і водія (JOIN)

Реалізовано як `OrderService.get_client_orders_with_driver`.

```sql
SELECT
    o.order_id,
    o.status,
    o.price,
    o.pickup_address,
    o.dropoff_address,
    c.brand || ' ' || c.model || ' (' || c.plate_number || ')' AS car,
    d.full_name AS driver_name,
    d.rating AS driver_rating
FROM orders o
JOIN cars c     ON o.car_id = c.car_id
JOIN drivers d  ON c.driver_id = d.driver_id
WHERE o.client_id = :client_id
ORDER BY o.created_at DESC, o.order_id DESC;
```

Результат для `client_id = 1`:

| order_id | status    | price  | car                      | driver_name    |
|----------|-----------|--------|--------------------------|----------------|
| 7        | cancelled | 200.00 | Renault Logan (CC2222DD) | Petro Bondar   |
| 2        | completed | 180.00 | Honda Civic (AA5678CC)   | Ivan Petrenko  |
| 1        | completed | 350.00 | Toyota Camry (AA1234BB)  | Ivan Petrenko  |