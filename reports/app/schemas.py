from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

RecordId = Annotated[int, Field(gt=0, le=2**63 - 1)]
Count = Annotated[int, Field(ge=0)]


class CoreGroup(BaseModel):
    model_config = ConfigDict(strict=True)

    id: RecordId
    name: Annotated[str, Field(min_length=1, max_length=60)]


class CoreGroups(BaseModel):
    model_config = ConfigDict(strict=True)

    items: list[CoreGroup]
    total: Count


class CoreContact(BaseModel):
    model_config = ConfigDict(strict=True)

    id: RecordId
    group_id: RecordId


class CoreContacts(BaseModel):
    model_config = ConfigDict(strict=True)

    items: list[CoreContact]
    total: Count
    page: Annotated[int, Field(gt=0)]
    page_size: Annotated[int, Field(gt=0, le=500)]


class GroupCount(BaseModel):
    group_id: int
    group_name: str
    contact_count: int


class GroupReport(BaseModel):
    total_contacts: int
    groups: list[GroupCount]


class Health(BaseModel):
    status: str
    service: str


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorBody
