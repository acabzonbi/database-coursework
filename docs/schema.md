# Схема бази даних

## Предметна область

Система таксі/виклику поїздок. Клієнти створюють замовлення, які виконуються автомобілями, що належать водіям. Кожне замовлення має один або кілька платежів.

## ER-діаграма

```mermaid
erDiagram
    DRIVERS ||--o{ CARS : "володіє"
    CLIENTS ||--o{ ORDERS : "створює"
    CARS    ||--o{ ORDERS : "виконує"
    ORDERS  ||--o{ PAYMENTS : "оплачується"

    DRIVERS {
        int driver_id PK
        varchar full_name
        varchar phone UK
        varchar license_number UK
        float rating "CHECK 0..5"
    }
    CARS {
        int car_id PK
        int driver_id FK "ON DELETE CASCADE"
        varchar brand
        varchar model
        varchar plate_number UK "CHECK довжина >= 5"
        varchar color
    }
    CLIENTS {
        int client_id PK
        varchar full_name
        varchar phone UK
        varchar email UK
    }
    ORDERS {
        int order_id PK
        int client_id FK "ON DELETE RESTRICT"
        int car_id FK "ON DELETE RESTRICT"
        varchar pickup_address
        varchar dropoff_address
        varchar status "CHECK enum"
        numeric price "CHECK >= 0"
        timestamp created_at
        timestamp completed_at
    }
    PAYMENTS {
        int payment_id PK
        int order_id FK "ON DELETE CASCADE"
        numeric amount "CHECK >= 0"
        varchar method "CHECK enum"
        varchar status "CHECK enum"
        timestamp paid_at
    }
```

## Таблиці

### drivers

Зберігає зареєстрованих водіїв.

| Стовпець        | Тип          | Обмеження                         | Опис                     |
|-----------------|--------------|-----------------------------------|--------------------------|
| driver_id       | SERIAL       | PRIMARY KEY                       | Ідентифікатор водія      |
| full_name       | VARCHAR(150) | NOT NULL                          | Повне ім'я               |
| phone           | VARCHAR(20)  | NOT NULL, UNIQUE                  | Номер телефону           |
| license_number  | VARCHAR(50)  | NOT NULL, UNIQUE                  | Номер водійського посвідчення |
| rating          | FLOAT        | NOT NULL, DEFAULT 5.0, CHECK 0..5 | Середній рейтинг |

Індекси: унікальні на phone, license_number.

Зв'язки: один-до-багатьох із `cars`.

### cars

Транспортні засоби, що належать водіям.

| Стовпець      | Тип          | Обмеження                            | Опис            |
|---------------|--------------|--------------------------------------|-----------------|
| car_id        | SERIAL       | PRIMARY KEY                          | Ідентифікатор автомобіля |
| driver_id     | INTEGER      | NOT NULL, FK - drivers(driver_id) ON DELETE CASCADE | Власник |
| brand         | VARCHAR(50)  | NOT NULL                             | Марка           |
| model         | VARCHAR(50)  | NOT NULL                             | Модель          |
| plate_number  | VARCHAR(20)  | NOT NULL, UNIQUE, CHECK довжина ≥ 5  | Номерний знак   |
| color         | VARCHAR(30)  | NOT NULL                             | Колір           |

Індекси: `idx_cars_driver_id` на `driver_id`.

Зв'язки: багато-до-одного з `drivers`, один-до-багатьох із `orders`.

### clients

Пасажири, які створюють замовлення.

| Стовпець   | Тип          | Обмеження                | Опис             |
|------------|--------------|--------------------------|------------------|
| client_id  | SERIAL       | PRIMARY KEY              | id клієнта       |
| full_name  | VARCHAR(150) | NOT NULL                 | Повне ім'я       |
| phone      | VARCHAR(20)  | NOT NULL, UNIQUE         | Телефон          |
| email      | VARCHAR(150) | NOT NULL, UNIQUE         | Електронна пошта |

Зв'язки: один-до-багатьох із `orders`.

### orders

Замовлення на поїздки.

| Стовпець         | Тип           | Обмеження                                        | Опис                   |
|------------------|---------------|--------------------------------------------------|------------------------|
| order_id         | SERIAL        | PRIMARY KEY                                      | id замовлення          |
| client_id        | INTEGER       | NOT NULL, FK - clients ON DELETE RESTRICT        | Клієнт                 |
| car_id           | INTEGER       | NOT NULL, FK - cars ON DELETE RESTRICT           | Призначений автомобіль |
| pickup_address   | VARCHAR(255)  | NOT NULL                                         | Місце посадки          |
| dropoff_address  | VARCHAR(255)  | NOT NULL                                         | Місце висадки          |
| status           | VARCHAR(30)   | NOT NULL, DEFAULT 'pending', CHECK (enum)        | Статус замовлення      |
| price            | NUMERIC(10,2) | NOT NULL, CHECK >= 0                             | Вартість поїздки       |
| created_at       | TIMESTAMP     | NOT NULL, DEFAULT now()                          | Час створення          |
| completed_at     | TIMESTAMP     | NULL                                             | Час завершення         |

Значення статусу: `pending`, `accepted`, `in_progress`, `completed`, `cancelled`.

Індекси: `idx_orders_status`, `idx_orders_client_id`, `idx_orders_created_at`.

Життєвий цикл (забезпечується в `services/validators.py`): `pending - accepted - in_progress - completed`; у `cancelled` можна перейти з будь-якого некінцевого статусу; `completed` і `cancelled` є кінцевими.

Зв'язки: багато-до-одного з `clients` і `cars`, один-до-багатьох із `payments`.

### payments

Платежі, пов'язані із замовленнями.

| Стовпець    | Тип           | Обмеження                                        | Опис              |
|-------------|---------------|--------------------------------------------------|-------------------|
| payment_id  | SERIAL        | PRIMARY KEY                                      | id платежу        |
| order_id    | INTEGER       | NOT NULL, FK - orders ON DELETE CASCADE          | Пов'язане замовлення |
| amount      | NUMERIC(10,2) | NOT NULL, CHECK >= 0                             | Сума              |
| method      | VARCHAR(30)   | NOT NULL, CHECK (cash/card/online)               | Спосіб оплати     |
| status      | VARCHAR(30)   | NOT NULL, DEFAULT 'pending', CHECK (enum)        | Статус платежу    |
| paid_at     | TIMESTAMP     | NULL                                             | Час оплати        |

Значення статусу: `pending`, `completed`, `failed`, `refunded`.

Індекси: `idx_payments_order_id` (використовується для `ON DELETE CASCADE` та для з'єднань з боку замовлень).

Платежі змінюються відповідно до статусу замовлення: замовлення `completed` - платежі зі статусом `pending` стають `completed` (встановлюється `paid_at`); замовлення `cancelled` - платежі `pending` стають `failed`, а `completed` - `refunded`.

## Проєктні рішення

- **Структура:** водії та автомобілі винесені в окремі таблиці, оскільки один водій може володіти кількома автомобілями (1:N); замовлення посилається на автомобіль, а водій визначається через нього, тому водій ніколи не зберігається двічі. Платежі винесені в окрему таблицю, оскільки замовлення може мати кілька спроб оплати (невдала оплата карткою, потім готівка).
- **Нормалізація (3НФ):** кожен неключовий атрибут залежить від ключа, від усього ключа і ні від чого, крім ключа; немає повторюваних груп і транзитивних залежностей (наприклад, дані водія не копіюються в `orders` чи `cars`).
- **Обмеження:** обмеження CHECK забезпечують допустимі значення статусів і способів оплати, невід'ємні грошові суми, діапазон рейтингу та довжину номерного знака на рівні бази даних, незалежно від коду застосунку. Ті самі правила перевіряються раніше в `services/validators.py`, щоб видавати зрозумілі повідомлення про помилки.
- **ON DELETE:** `CASCADE` для автомобілів при видаленні водія та для платежів при видаленні замовлення; `RESTRICT` для замовлень, тому клієнта чи автомобіль з історією видалити не можна.
- **Стратегія індексування:** індекси на кожному зовнішньому ключі (`cars.driver_id`, `orders.client_id`, `payments.order_id`) для з'єднань і каскадів, а також на `orders.status` і `orders.created_at` для найчастіших фільтрів і сортувань. Обмеження UNIQUE вже створюють індекси на телефоні, e-mail, посвідченні та номерному знаку.
- **Міграції:** `migrations/001_initial_schema.sql` (DDL) та `002_add_indexes.sql` застосовуються скриптом `src/migrate.py` і фіксуються в `schema_migrations`. Тест порівнює мігровану базу даних з ORM-моделями (таблиці, стовпці, індекси, обмеження CHECK), щоб вони не могли розійтися.
- **Паралельний доступ:** оновлення замовлень використовують `SELECT ... FOR UPDATE`, тому одночасні зміни одного замовлення виконуються послідовно; необов'язковий `expected_current_status` додає зверху оптимістичну перевірку.

## Компроміси

- `status`, `method` мають тип `VARCHAR` + CHECK замість PostgreSQL `ENUM`: додавання значення - це проста зміна обмеження замість `ALTER TYPE`.
- `rating` - звичайний стовпець `FLOAT`; у реальній системі він обчислювався б із таблиці оцінок (тут денормалізовано для простоти).
- `orders.price` і `payments.amount` в принципі можуть відрізнятися (кілька платежів на замовлення); база даних не гарантує, що сума платежів дорівнює вартості.
- `orders.car_id` є обов'язковим, тобто автомобіль призначається під час створення замовлення (окремого кроку диспетчеризації немає).
- Фізичне видалення застосовується лише до скасованих замовлень, при цьому також видаляється історія їхніх платежів. Для реальних фінансових даних краще було б м'яке видалення (`deleted_at`); тут воно не знадобилося, оскільки завдання допускає фізичне видалення.

