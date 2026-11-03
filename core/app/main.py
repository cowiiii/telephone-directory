from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from pydantic import BeforeValidator, StringConstraints
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .db import get_session
from .errors import database_error, error_responses, http_error, unexpected_error, validation_error
from .models import Contact, Group
from .schemas import (
    MAX_ID,
    PHONE_SEARCH_FORMAT,
    ContactInput,
    ContactPage,
    ContactPatch,
    ContactView,
    GroupInput,
    GroupList,
    GroupView,
    Health,
    phone_digits,
    trim_text,
)

app = FastAPI(
    title="Телефонный справочник",
    description="Группы и контакты. Поиск, фильтрация и перенос контактов между группами.",
    version="1.1.0",
)
app.add_exception_handler(RequestValidationError, validation_error)
app.add_exception_handler(DBAPIError, database_error)
app.add_exception_handler(StarletteHTTPException, http_error)

Db = Annotated[Session, Depends(get_session)]
RecordId = Annotated[int, Path(ge=1, le=MAX_ID, description="Идентификатор записи")]
Search = Annotated[str, StringConstraints(max_length=120), BeforeValidator(trim_text)]
GROUP_IN_USE = "Сначала перенесите или удалите контакты этой группы"
CONFLICT_MESSAGES = {
    "uq_groups_lower_name": "Группа с таким названием уже существует",
    "fk_contacts_group_id": "Группа была удалена другим запросом",
}


# вход: request — запрос, call_next — передача запроса маршруту
# выход: штатный ответ или JSON 500
# назначение: обработать неожиданный сбой без вывода стека и данных запроса
@app.middleware("http")
async def handle_unexpected(
    request: Request, call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    try:
        return await call_next(request)
    except Exception as exc:
        return await unexpected_error(request, exc)


# вход: db — сессия БД, group_id — идентификатор группы
# выход: группа или HTTP 404
# назначение: проверить наличие группы перед чтением или изменением
def get_group(db: Session, group_id: int) -> Group:
    group = db.get(Group, group_id)
    if group is None:
        raise HTTPException(404, "Группа не найдена")
    return group


# вход: db — сессия БД, contact_id — идентификатор контакта
# выход: контакт или HTTP 404
# назначение: проверить наличие контакта перед чтением или изменением
def get_contact(db: Session, contact_id: int) -> Contact:
    contact = db.get(Contact, contact_id)
    if contact is None:
        raise HTTPException(404, "Контакт не найден")
    return contact


# вход: db — сессия БД, deleting_group — признак удаления группы
# выход: нет
# назначение: сохранить изменение и перевести конфликты PostgreSQL в ошибки API
def commit(db: Session, *, deleting_group: bool = False) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        # Ограничения срабатывают и при гонке запросов после проверки наличия группы.
        diagnostics = getattr(exc.orig, "diag", None)
        constraint = getattr(diagnostics, "constraint_name", None)
        if deleting_group and constraint == "fk_contacts_group_id":
            raise HTTPException(409, GROUP_IN_USE) from exc
        if constraint in CONFLICT_MESSAGES:
            raise HTTPException(409, CONFLICT_MESSAGES[constraint]) from exc
        raise
    except StaleDataError as exc:
        db.rollback()
        raise HTTPException(404, "Запись уже удалена") from exc


# вход: db — сессия БД
# выход: статус готовности основного API
# назначение: проверить соединение с PostgreSQL
@app.get("/health", tags=["Состояние"], summary="Готовность основного API", responses=error_responses())
def health(db: Db) -> Health:
    db.execute(text("SELECT 1"))
    return Health(status="ok", service="core")


# вход: db — сессия БД
# выход: все группы по имени и их количество
# назначение: получить группы, включая пустые
@app.get("/api/v1/groups", tags=["Группы"], summary="Список групп", responses=error_responses())
def list_groups(db: Db) -> GroupList:
    groups = db.scalars(select(Group).order_by(func.lower(Group.name), Group.id)).all()
    return GroupList(items=groups, total=len(groups))


# вход: id — идентификатор группы, db — сессия БД
# выход: данные группы
# назначение: прочитать одну группу
@app.get("/api/v1/groups/{id}", tags=["Группы"], summary="Получить группу",
         response_model=GroupView, responses=error_responses(404, 422))
def read_group(id: RecordId, db: Db) -> Group:
    return get_group(db, id)


# вход: payload — название новой группы, db — сессия БД
# выход: созданная группа
# назначение: сохранить новое уникальное название
@app.post("/api/v1/groups", tags=["Группы"], summary="Создать группу", status_code=201,
          response_model=GroupView, responses=error_responses(409, 422))
def create_group(payload: GroupInput, db: Db) -> Group:
    group = Group(name=payload.name)
    db.add(group)
    commit(db)
    return group


# вход: id — идентификатор группы, payload — новое название, db — сессия БД
# выход: переименованная группа
# назначение: обновить название существующей группы
@app.patch("/api/v1/groups/{id}", tags=["Группы"], summary="Переименовать группу",
           response_model=GroupView, responses=error_responses(404, 409, 422))
def rename_group(id: RecordId, payload: GroupInput, db: Db) -> Group:
    group = get_group(db, id)
    group.name = payload.name
    commit(db)
    return group


# вход: id — идентификатор группы, db — сессия БД
# выход: HTTP 204 без тела
# назначение: удалить группу, если у неё нет контактов
@app.delete("/api/v1/groups/{id}", tags=["Группы"], summary="Удалить пустую группу",
            status_code=204, responses=error_responses(404, 409, 422))
def delete_group(id: RecordId, db: Db) -> Response:
    group = get_group(db, id)
    linked_contact = db.scalar(select(Contact.id).where(Contact.group_id == id).limit(1))
    if linked_contact is not None:
        raise HTTPException(409, GROUP_IN_USE)
    db.delete(group)
    commit(db, deleting_group=True)
    return Response(status_code=204)


# вход: db — сессия БД, search — запрос, group_id — группа, page и page_size — параметры страницы
# выход: страница контактов и общее количество совпадений
# назначение: совместить фильтр группы с поиском по имени или телефону
@app.get("/api/v1/contacts", tags=["Контакты"], summary="Поиск и список контактов",
         responses=error_responses(404, 422))
def list_contacts(
    db: Db,
    search: Annotated[Search, Query(description="Часть имени или телефона")] = "",
    group_id: Annotated[int | None, Query(ge=1, le=MAX_ID, description="Фильтр по группе")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500)] = 20,
) -> ContactPage:
    # Счётчик и страница читают один снимок, даже если контакты изменяются между запросами SQL.
    db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
    filters = []
    if group_id is not None:
        get_group(db, group_id)
        filters.append(Contact.group_id == group_id)
    if search:
        # Экранируем шаблоны SQL, чтобы проценты и подчёркивания искались буквально.
        escaped = search.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        name_match = Contact.name.ilike(f"%{escaped}%", escape="!")
        digits = phone_digits(search)
        if digits and PHONE_SEARCH_FORMAT.fullmatch(search):
            filters.append(or_(name_match, Contact.phone_digits.contains(digits)))
        else:
            filters.append(name_match)
    total = db.scalar(select(func.count()).select_from(Contact).where(*filters)) or 0
    offset = (page - 1) * page_size
    items = []
    if offset < total:
        query = select(Contact).where(*filters).order_by(func.lower(Contact.name), Contact.id)
        items = list(db.scalars(query.offset(offset).limit(page_size)))
    return ContactPage(items=items, total=total, page=page, page_size=page_size)


# вход: id — идентификатор контакта, db — сессия БД
# выход: данные контакта
# назначение: прочитать один контакт
@app.get("/api/v1/contacts/{id}", tags=["Контакты"], summary="Получить контакт",
         response_model=ContactView, responses=error_responses(404, 422))
def read_contact(id: RecordId, db: Db) -> Contact:
    return get_contact(db, id)


# вход: payload — данные нового контакта, db — сессия БД
# выход: созданный контакт
# назначение: сохранить контакт в существующей группе
@app.post("/api/v1/contacts", tags=["Контакты"], summary="Создать контакт", status_code=201,
          response_model=ContactView, responses=error_responses(404, 409, 422))
def create_contact(payload: ContactInput, db: Db) -> Contact:
    get_group(db, payload.group_id)
    contact = Contact(**payload.model_dump(), phone_digits=phone_digits(payload.phone))
    db.add(contact)
    commit(db)
    return contact


# вход: id — идентификатор контакта, payload — изменённые поля, db — сессия БД
# выход: обновлённый контакт
# назначение: изменить выбранные поля и при необходимости перенести контакт
@app.patch("/api/v1/contacts/{id}", tags=["Контакты"], summary="Изменить или перенести контакт",
           response_model=ContactView, responses=error_responses(404, 409, 422))
def update_contact(id: RecordId, payload: ContactPatch, db: Db) -> Contact:
    contact = get_contact(db, id)
    changes = payload.model_dump(exclude_unset=True)
    if "group_id" in changes:
        get_group(db, changes["group_id"])
    if "phone" in changes:
        changes["phone_digits"] = phone_digits(changes["phone"])
    for field, value in changes.items():
        setattr(contact, field, value)
    contact.updated_at = datetime.now(UTC)
    commit(db)
    return contact


# вход: id — идентификатор контакта, db — сессия БД
# выход: HTTP 204 без тела
# назначение: удалить существующий контакт
@app.delete("/api/v1/contacts/{id}", tags=["Контакты"], summary="Удалить контакт",
            status_code=204, responses=error_responses(404, 422))
def delete_contact(id: RecordId, db: Db) -> Response:
    db.delete(get_contact(db, id))
    commit(db)
    return Response(status_code=204)
