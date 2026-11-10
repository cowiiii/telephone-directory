import logging
import os
from collections.abc import AsyncIterator

import httpx
from fastapi import HTTPException
from pydantic import BaseModel

logger = logging.getLogger(__name__)

UNAVAILABLE = "Основной сервис временно недоступен. Попробуйте обновить отчёт позже."
INVALID_RESPONSE = "Основной сервис вернул некорректные данные для отчёта."


# вход: нет
# выход: HTTP-клиент для одного запроса отчёта
# назначение: переиспользовать соединение для всех страниц и установить таймаут
async def get_core_client() -> AsyncIterator[httpx.AsyncClient]:
    base_url = os.getenv("CORE_API_BASE_URL", "http://core:8000/api/v1").rstrip("/")
    async with httpx.AsyncClient(base_url=base_url, timeout=4.0, trust_env=False) as client:
        yield client


# вход: client — клиент core, path — маршрут, schema — ожидаемая модель, params — параметры страницы
# выход: проверенный ответ основного API
# назначение: отличить недоступность сервиса от нарушения контракта
async def read_core[ResponseModel: BaseModel](
    client: httpx.AsyncClient,
    path: str,
    schema: type[ResponseModel],
    params: dict[str, int] | None = None,
) -> ResponseModel:
    try:
        response = await client.get(path, params=params)
    except httpx.DecodingError as exc:
        raise HTTPException(502, INVALID_RESPONSE) from exc
    except httpx.RequestError as exc:
        logger.warning("Ошибка запроса core %s (%s)", path, type(exc).__name__)
        raise HTTPException(503, UNAVAILABLE) from exc

    # Серверный сбой core означает недоступность отчёта, а ошибочный формат — нарушение контракта.
    if response.status_code >= 500:
        logger.warning("Основной API вернул %s для %s", response.status_code, path)
        raise HTTPException(503, UNAVAILABLE)
    if response.status_code != 200:
        raise HTTPException(502, INVALID_RESPONSE)
    try:
        return schema.model_validate_json(response.content)
    except ValueError as exc:
        raise HTTPException(502, INVALID_RESPONSE) from exc
