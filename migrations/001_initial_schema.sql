-- 001: initial schema (tables, keys, CHECK constraints)

CREATE TABLE drivers (
    driver_id      SERIAL       PRIMARY KEY,
    full_name      VARCHAR(150) NOT NULL,
    phone          VARCHAR(20)  NOT NULL UNIQUE,
    license_number VARCHAR(50)  NOT NULL UNIQUE,
    rating         DOUBLE PRECISION NOT NULL DEFAULT 5.0,
    CONSTRAINT ck_driver_rating CHECK (rating >= 0 AND rating <= 5)
);

CREATE TABLE cars (
    car_id       SERIAL      PRIMARY KEY,
    driver_id    INTEGER     NOT NULL REFERENCES drivers (driver_id) ON DELETE CASCADE,
    brand        VARCHAR(50) NOT NULL,
    model        VARCHAR(50) NOT NULL,
    plate_number VARCHAR(20) NOT NULL UNIQUE,
    color        VARCHAR(30) NOT NULL,
    CONSTRAINT ck_plate_length CHECK (length(plate_number) >= 5)
);

CREATE TABLE clients (
    client_id SERIAL       PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    phone     VARCHAR(20)  NOT NULL UNIQUE,
    email     VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE orders (
    order_id        SERIAL        PRIMARY KEY,
    client_id       INTEGER       NOT NULL REFERENCES clients (client_id) ON DELETE RESTRICT,
    car_id          INTEGER       NOT NULL REFERENCES cars (car_id) ON DELETE RESTRICT,
    pickup_address  VARCHAR(255)  NOT NULL,
    dropoff_address VARCHAR(255)  NOT NULL,
    status          VARCHAR(30)   NOT NULL DEFAULT 'pending',
    price           NUMERIC(10,2) NOT NULL,
    created_at      TIMESTAMP     NOT NULL DEFAULT now(),
    completed_at    TIMESTAMP,
    CONSTRAINT ck_order_status CHECK (status IN ('pending', 'accepted', 'in_progress', 'completed', 'cancelled')),
    CONSTRAINT ck_order_price  CHECK (price >= 0)
);

CREATE TABLE payments (
    payment_id SERIAL        PRIMARY KEY,
    order_id   INTEGER       NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    amount     NUMERIC(10,2) NOT NULL,
    method     VARCHAR(30)   NOT NULL,
    status     VARCHAR(30)   NOT NULL DEFAULT 'pending',
    paid_at    TIMESTAMP,
    CONSTRAINT ck_payment_method CHECK (method IN ('cash', 'card', 'online')),
    CONSTRAINT ck_payment_status CHECK (status IN ('pending', 'completed', 'failed', 'refunded')),
    CONSTRAINT ck_payment_amount CHECK (amount >= 0)
);
