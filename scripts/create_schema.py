"""Создание таблиц БД. Запуск: python -m scripts.create_schema"""
from sqlalchemy import text

from app.db import engine
from app.models import Base

APPEND_ONLY = [
    """
    CREATE OR REPLACE FUNCTION forbid_history_change() RETURNS trigger AS $$
    BEGIN
        RAISE EXCEPTION 'history is append-only';
    END $$ LANGUAGE plpgsql
    """,
    """
    CREATE OR REPLACE TRIGGER history_append_only
    BEFORE UPDATE OR DELETE ON pass_request_history
    FOR EACH ROW EXECUTE FUNCTION forbid_history_change()
    """,
]


def main() -> None:
    Base.metadata.create_all(engine)
    with engine.begin() as conn:
        for statement in APPEND_ONLY:
            conn.execute(text(statement))
    print("Схема БД создана")


if __name__ == "__main__":
    main()
