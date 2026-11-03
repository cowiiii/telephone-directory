import re
from datetime import datetime
from typing import Annotated, Self

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, StringConstraints
from pydantic import field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema
from pydantic_core import PydanticCustomError

MAX_ID = 2**63 - 1
PHONE_FORMAT = re.compile(r"\+?[0-9 ()-]+")
PHONE_SEARCH_FORMAT = re.compile(r"[0-9+ ()-]+")
ASCII_DIGITS = re.compile(r"[^0-9]")


# вход: value — строка из запроса или значение другого типа
# выход: обрезанная строка или исходное значение для проверки типа
# назначение: нормализовать пробелы и отклонить нулевые байты до записи в PostgreSQL
def trim_text(value: object) -> object:
    if not isinstance(value, str):
        return value
    if "\x00" in value:
        raise PydanticCustomError("invalid_text", "Строка содержит недопустимый символ")
    return value.strip()


# вход: phone — исходная строка телефона
# выход: последовательность цифр ASCII
# назначение: подготовить номер или поисковый запрос для сравнения по цифрам
def phone_digits(phone: str) -> str:
    # Формат отображения хранится отдельно, поэтому здесь оставляем только цифры.
    return ASCII_DIGITS.sub("", phone)


# вход: value — исходное значение телефона
# выход: обрезанный номер с сохранённым форматированием
# назначение: проверить длину исходной строки и допустимый формат номера
def validate_phone(value: object) -> object:
    if not isinstance(value, str):
        return value
    phone = value.strip()
    if len(value) > 32 or not PHONE_FORMAT.fullmatch(phone) or not 5 <= len(phone_digits(phone)) <= 20:
        raise PydanticCustomError("invalid_phone", "Введите телефон с 5–20 цифрами, длиной до 32 символов")
    return phone


# вход: value — необязательное примечание из запроса
# выход: примечание, null или значение для последующей проверки типа
# назначение: привести пустое примечание к null
def normalize_note(value: object) -> object:
    if isinstance(value, str):
        if len(value) > 2000:
            raise PydanticCustomError("long_note", "Примечание должно содержать не более 2000 символов")
        if not trim_text(value):
            return None
    return value


# вход: value — исходное значение email
# выход: обрезанный адрес или исходное значение для проверки типа
# назначение: ограничить длину адреса до нормализации EmailStr
def prepare_email(value: object) -> object:
    email = trim_text(value)
    if isinstance(email, str):
        return check_email_length(email)
    return email


# вход: email — адрес, нормализованный EmailStr
# выход: валидный адрес электронной почты
# назначение: проверить длину адреса после нормализации Pydantic
def check_email_length(email: str) -> str:
    if len(email) > 254:
        raise PydanticCustomError("long_email", "Email должен содержать не более 254 символов")
    return email


GroupName = Annotated[str, StringConstraints(min_length=1, max_length=60), BeforeValidator(trim_text)]
ContactName = Annotated[str, StringConstraints(min_length=1, max_length=120), BeforeValidator(trim_text)]
Phone = Annotated[str, StringConstraints(min_length=1, max_length=32), BeforeValidator(validate_phone)]
Email = Annotated[EmailStr, BeforeValidator(prepare_email), AfterValidator(check_email_length)]
NoteInput = Annotated[str | None, Field(max_length=2000), BeforeValidator(normalize_note)]
GroupId = Annotated[int, Field(strict=True, gt=0, le=MAX_ID)]


class GroupInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: GroupName


class ContactInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ContactName
    phone: Phone
    email: Email
    group_id: GroupId
    note: NoteInput = None


class ContactPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: ContactName | SkipJsonSchema[None] = None
    phone: Phone | SkipJsonSchema[None] = None
    email: Email | SkipJsonSchema[None] = None
    group_id: GroupId | SkipJsonSchema[None] = None
    note: NoteInput = None

    # вход: cls — класс схемы, value — переданное значение обязательного поля
    # выход: значение для валидации поля
    # назначение: разрешить пропущенные поля и отклонить явно переданный null
    @field_validator("name", "phone", "email", "group_id", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise PydanticCustomError("required_field", "Поле обязательно")
        return value

    # вход: self — проверенные данные частичного изменения
    # выход: данные частичного изменения
    # назначение: отклонить PATCH без изменений
    @model_validator(mode="after")
    def require_changes(self) -> Self:
        if not self.model_fields_set:
            raise PydanticCustomError("empty_patch", "Укажите хотя бы одно поле для изменения")
        return self


class GroupView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class ContactView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    phone: str
    email: str
    note: str | None
    group_id: int
    created_at: datetime
    updated_at: datetime


class GroupList(BaseModel):
    items: list[GroupView]
    total: int


class ContactPage(BaseModel):
    items: list[ContactView]
    total: int
    page: int
    page_size: int


class Health(BaseModel):
    status: str
    service: str
