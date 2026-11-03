import logging
from http import HTTPStatus

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DBAPIError, InterfaceError, OperationalError
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[ErrorDetail] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


MESSAGES = {
    404: "Запись не найдена",
    405: "Этот метод запроса не поддерживается",
    409: "Изменение конфликтует с текущим состоянием справочника",
    422: "Проверьте корректность введённых данных",
    500: "Не удалось выполнить операцию",
    503: "База данных временно недоступна",
}


# вход: statuses — HTTP-статусы ошибок для маршрута
# выход: описания ошибок для OpenAPI
# назначение: документировать общий формат ошибок и сбои базы данных
def error_responses(*statuses: int) -> dict:
    return {
        status: {"model": ErrorResponse, "description": MESSAGES[status]}
        for status in (*statuses, 500, 503)
    }


# вход: status — HTTP-статус, code — код ошибки, message — текст, details — ошибки полей
# выход: JSON-ответ с оболочкой error
# назначение: сформировать публичный ответ без внутренних данных
def error_response(status: int, code: str, message: str, details: list[ErrorDetail] | None = None) -> JSONResponse:
    payload = ErrorResponse(error=ErrorBody(code=code, message=message, details=details))
    return JSONResponse(status_code=status, content=payload.model_dump(exclude_none=True))


# вход: issue — описание отдельной ошибки Pydantic
# выход: краткое сообщение об ошибке на русском
# назначение: объяснить ошибку поля без показа введённых данных
def validation_message(issue: dict) -> str:
    kind = issue["type"]
    if kind.startswith(("invalid_", "long_", "required_field", "empty_patch")):
        return issue["msg"]
    if kind in {"missing", "string_too_short"}:
        return "Поле обязательно"
    if kind == "string_too_long" or kind == "too_long":
        return f"Не более {issue['ctx']['max_length']} символов"
    if kind == "greater_than_equal":
        return f"Введите целое число от {issue['ctx']['ge']}"
    if kind == "less_than_equal":
        return f"Введите целое число не больше {issue['ctx']['le']}"
    if kind == "greater_than":
        return "Введите положительное целое число"
    return {
        "int_type": "Введите целое число",
        "int_parsing": "Введите целое число",
        "string_type": "Введите текст",
        "extra_forbidden": "Неизвестное поле",
        "json_invalid": "Некорректный JSON",
        "value_error": "Введите корректный email",
    }.get(kind, "Некорректное значение")


# вход: request — HTTP-запрос, exc — ошибки разбора или проверки запроса
# выход: JSON 422 с сообщениями по полям
# назначение: заменить стандартный формат ошибок FastAPI
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    details = []
    for issue in exc.errors():
        location = issue["loc"][1:]
        field = ".".join(str(part) for part in location) if location else str(issue["loc"][0])
        if issue["type"] == "json_invalid":
            field = "body"
        details.append(ErrorDetail(field=field, message=validation_message(issue)))
    return error_response(422, "VALIDATION_ERROR", MESSAGES[422], details)


# вход: request — HTTP-запрос, exc — ожидаемая HTTP-ошибка
# выход: JSON-ответ с кодом и сообщением
# назначение: унифицировать ошибки маршрутизации и предметные ошибки
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    status = exc.status_code
    code = HTTPStatus(status).name
    message = MESSAGES.get(status, "Не удалось обработать запрос")
    if status in {404, 409, 422} and isinstance(exc.detail, str):
        # Стандартный текст Starlette для неизвестного URL оставляем за пределами ответа.
        if exc.detail != HTTPStatus(status).phrase:
            message = exc.detail
    if status == 422:
        code = "VALIDATION_ERROR"
    response = error_response(status, code, message)
    if exc.headers:
        response.headers.update(exc.headers)
    return response


# вход: request — HTTP-запрос, exc — сбой драйвера PostgreSQL
# выход: JSON 503 при недоступной базе или JSON 500 для других сбоев
# назначение: различить сбой соединения и неожиданную ошибку запроса
async def database_error(request: Request, exc: DBAPIError) -> JSONResponse:
    if isinstance(exc, (OperationalError, InterfaceError)) or exc.connection_invalidated:
        logger.warning("PostgreSQL недоступен (%s)", type(exc).__name__)
        return error_response(503, "SERVICE_UNAVAILABLE", MESSAGES[503])
    return await unexpected_error(request, exc)


# вход: request — HTTP-запрос, exc — неожиданное исключение
# выход: JSON 500 с общим сообщением
# назначение: зарегистрировать тип ошибки без публикации чувствительных подробностей
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Сбой обработки %s (%s)", request.method, type(exc).__name__)
    return error_response(500, "INTERNAL_ERROR", MESSAGES[500])
