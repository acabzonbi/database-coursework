from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.database import engine as default_engine

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent / "migrations"


def apply_migrations(engine: Engine = default_engine) -> list[str]:
    applied_now: list[str] = []
    with engine.begin() as conn:
        tracking_exists = conn.execute(
            text("SELECT to_regclass('public.schema_migrations') IS NOT NULL")).scalar()
        legacy_schema = conn.execute(
            text("SELECT to_regclass('public.drivers') IS NOT NULL")).scalar()
        conn.execute(text(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " filename VARCHAR(255) PRIMARY KEY,"
            " applied_at TIMESTAMP NOT NULL DEFAULT now())"
        ))
        if legacy_schema and not tracking_exists:
            print("Existing schema detected: marking 001_initial_schema.sql as applied.")
            conn.execute(text("INSERT INTO schema_migrations (filename) VALUES ('001_initial_schema.sql')"))
        done = {row[0] for row in conn.execute(text("SELECT filename FROM schema_migrations"))}
        for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
            if path.name in done:
                continue
            conn.exec_driver_sql(path.read_text(encoding="utf-8"))
            conn.execute(text("INSERT INTO schema_migrations (filename) VALUES (:f)"), {"f": path.name})
            applied_now.append(path.name)
    return applied_now


if __name__ == "__main__":
    applied = apply_migrations()
    print("Applied migrations:", ", ".join(applied) if applied else "none (up to date)")



