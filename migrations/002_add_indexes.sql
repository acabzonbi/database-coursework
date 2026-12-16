-- 002: indexes for foreign keys and frequently filtered columns

CREATE INDEX IF NOT EXISTS idx_cars_driver_id    ON cars (driver_id);
CREATE INDEX IF NOT EXISTS idx_orders_client_id  ON orders (client_id);
CREATE INDEX IF NOT EXISTS idx_orders_status     ON orders (status);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders (created_at);
CREATE INDEX IF NOT EXISTS idx_payments_order_id ON payments (order_id);
