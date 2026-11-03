from alembic import context

from app.db import engine
from app.models import Base


# вход: нет
# выход: нет
# назначение: сформировать SQL миграций без подключения к базе
def run_offline() -> None:
    context.configure(
        url=engine.url, target_metadata=Base.metadata, literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


# вход: нет
# выход: нет
# назначение: применить миграции в транзакции PostgreSQL
def run_online() -> None:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            # Одновременные старты core не должны дважды выполнять первую миграцию.
            connection.exec_driver_sql("SELECT pg_advisory_xact_lock(83421917)")
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
