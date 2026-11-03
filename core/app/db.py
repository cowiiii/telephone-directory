import os
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

# Передача пароля отдельным полем позволяет использовать специальные символы.
database_url = os.getenv("DATABASE_URL") or URL.create(
    "postgresql+psycopg",
    username=os.getenv("POSTGRES_USER", "phonebook"),
    password=os.getenv("POSTGRES_PASSWORD", "phonebook_local"),
    host=os.getenv("POSTGRES_HOST", "localhost"),
    database=os.getenv("POSTGRES_DB", "phonebook"),
)
engine = create_engine(
    database_url, pool_pre_ping=True, hide_parameters=True,
    connect_args={"connect_timeout": 3},
)


# вход: нет
# выход: сессия PostgreSQL на время запроса
# назначение: освободить соединение по завершении запроса
def get_session() -> Iterator[Session]:
    with Session(engine, expire_on_commit=False) as session:
        yield session
