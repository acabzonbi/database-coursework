from sqlalchemy import inspect, text

from src.migrate import apply_migrations
from src.models import Base


def test_migrations_are_recorded_and_idempotent(test_engine):
    with test_engine.connect() as conn:
        names = [r[0] for r in conn.execute(text("SELECT filename FROM schema_migrations ORDER BY filename"))]
    assert names == ["001_initial_schema.sql", "002_add_indexes.sql"]
    assert apply_migrations(test_engine) == []  # nothing left to apply


def test_tables_and_columns_match_models(test_engine):
    insp = inspect(test_engine)
    db_tables = set(insp.get_table_names()) - {"schema_migrations"}
    assert db_tables == set(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        assert {c["name"] for c in insp.get_columns(name)} == {c.name for c in table.columns}, name


def test_indexes_and_check_constraints_match_models(test_engine):
    insp = inspect(test_engine)
    for name, table in Base.metadata.tables.items():
        db_indexes = {i["name"] for i in insp.get_indexes(name) if not i.get("unique")}
        assert db_indexes == {i.name for i in table.indexes}, f"indexes differ for {name}"
        db_checks = {c["name"] for c in insp.get_check_constraints(name)}
        model_checks = {c.name for c in table.constraints if c.__class__.__name__ == "CheckConstraint"}
        assert db_checks == model_checks, f"CHECK constraints differ for {name}"


def test_legacy_database_without_migration_history_is_adopted(test_engine):
    """A DB created by an older version (tables exist, no schema_migrations)
    must be adopted, not crash with 'relation already exists'."""
    from src.migrate import MIGRATIONS_DIR

    def reset():
        with test_engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))

    reset()
    try:
        with test_engine.begin() as conn:  # застарілий стан: таблиці + один індекс, без історії
            conn.exec_driver_sql((MIGRATIONS_DIR / "001_initial_schema.sql").read_text(encoding="utf-8"))
            conn.execute(text("CREATE INDEX idx_orders_status ON orders (status)"))

        assert apply_migrations(test_engine) == ["002_add_indexes.sql"]
        with test_engine.connect() as conn:
            names = [r[0] for r in conn.execute(text("SELECT filename FROM schema_migrations ORDER BY 1"))]
        assert names == ["001_initial_schema.sql", "002_add_indexes.sql"]
        assert {i["name"] for i in inspect(test_engine).get_indexes("payments")} == {"idx_payments_order_id"}
    finally:
        reset()
        apply_migrations(test_engine)  # відновити нормальну схему для інших тестів
