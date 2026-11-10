import logging
from collections.abc import Awaitable, Callable
from http import HTTPStatus
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .client import INVALID_RESPONSE, UNAVAILABLE, get_core_client, read_core
from .schemas import CoreContacts, CoreGroups, ErrorBody, ErrorResponse, GroupCount, GroupReport, Health

app = FastAPI(
    title="Отчёты телефонного справочника",
    description="Количество контактов по группам. Данные запрашиваются из основного API по HTTP.",
    version="1.1.0",
)
logger = logging.getLogger(__name__)
PAGE_SIZE = 500


# вход: status — HTTP-статус, code — код ошибки, message — сообщение
# выход: JSON с оболочкой error
# назначение: предоставить единый контракт ошибок
def error_response(status: int, code: str, message: str) -> JSONResponse:
    payload = ErrorResponse(error=ErrorBody(code=code, message=message))
    return JSONResponse(status_code=status, content=payload.model_dump())


# вход: request — HTTP-запрос, exc — ожидаемая HTTP-ошибка
# выход: JSON-ответ об ошибке
# назначение: показать русское сообщение о сбое отчёта или маршрута
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    errors = {
        404: ("NOT_FOUND", "Маршрут не найден"),
        405: ("METHOD_NOT_ALLOWED", "Этот метод запроса не поддерживается"),
        502: ("UPSTREAM_ERROR", INVALID_RESPONSE),
        503: ("UPSTREAM_UNAVAILABLE", UNAVAILABLE),
    }
    code, message = errors.get(exc.status_code, (HTTPStatus(exc.status_code).name, "Ошибка запроса"))
    response = error_response(exc.status_code, code, message)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


# вход: request — запрос, call_next — передача запроса маршруту
# выход: штатный ответ или JSON 500
# назначение: обработать неожиданный сбой без раскрытия внутренних данных
@app.middleware("http")
async def handle_unexpected(
    request: Request, call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    try:
        return await call_next(request)
    except Exception as exc:
        logger.error("Сбой обработки %s (%s)", request.method, type(exc).__name__)
        return error_response(500, "INTERNAL_ERROR", "Не удалось построить отчёт")


# вход: нет
# выход: статус готовности отчётного API
# назначение: проверить готовность сервиса без обращения к core
@app.get("/health", tags=["Состояние"], summary="Готовность отчётного API")
def health() -> Health:
    return Health(status="ok", service="reports")


# вход: client — HTTP-клиент основного API, rows — счётчики по идентификаторам групп
# выход: общее число учтённых контактов
# назначение: обработать все страницы и отклонить неполный или повторяющийся набор данных
async def count_contacts(client: httpx.AsyncClient, rows: dict[int, GroupCount]) -> int:
    page = 1
    total = None
    seen_ids: set[int] = set()
    while True:
        # Даже для пустого справочника первая страница подтверждает, что core доступен.
        contacts = await read_core(client, "/contacts", CoreContacts, {"page": page, "page_size": PAGE_SIZE})
        if total is None:
            total = contacts.total
        expected_size = min(PAGE_SIZE, total - len(seen_ids))
        if (
            contacts.total != total or contacts.page != page or contacts.page_size != PAGE_SIZE
            or len(contacts.items) != expected_size
        ):
            raise HTTPException(502, INVALID_RESPONSE)

        for contact in contacts.items:
            if contact.id in seen_ids or contact.group_id not in rows:
                raise HTTPException(502, INVALID_RESPONSE)
            seen_ids.add(contact.id)
            rows[contact.group_id].contact_count += 1
        if len(seen_ids) == total:
            return len(seen_ids)
        page += 1


# вход: client — HTTP-клиент основного API
# выход: количество контактов в каждой группе и всего
# назначение: построить актуальный отчёт по данным core
@app.get(
    "/api/v1/reports/groups",
    tags=["Отчёты"],
    summary="Количество контактов по группам",
    responses={
        502: {"model": ErrorResponse, "description": INVALID_RESPONSE},
        503: {"model": ErrorResponse, "description": UNAVAILABLE},
        500: {"model": ErrorResponse, "description": "Неожиданная ошибка построения отчёта"},
    },
)
async def groups_report(client: Annotated[httpx.AsyncClient, Depends(get_core_client)]) -> GroupReport:
    groups = await read_core(client, "/groups", CoreGroups)
    rows: dict[int, GroupCount] = {}
    for group in groups.items:
        if group.id in rows or not group.name.strip():
            raise HTTPException(502, INVALID_RESPONSE)
        rows[group.id] = GroupCount(group_id=group.id, group_name=group.name, contact_count=0)
    if len(rows) != groups.total:
        raise HTTPException(502, INVALID_RESPONSE)

    total = await count_contacts(client, rows)
    # Сохраняем сортировку core, которая учитывает правила сравнения имён в PostgreSQL.
    return GroupReport(total_contacts=total, groups=list(rows.values()))
