"""Pydantic-схемы запросов и ответов."""
import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Badge = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Doc = Annotated[str, StringConstraints(strip_whitespace=True, min_length=4, max_length=100)]
Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Zone = Literal["general", "restricted"]


class PassRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visitor_name: Name
    visitor_document: Doc
    visitor_organization: Name | None = None
    purpose: Name
    access_zone: Zone = "general"
    visit_date_from: date
    visit_date_to: date

    @model_validator(mode="after")
    def check_dates(self):
        if self.visit_date_to < self.visit_date_from:
            raise ValueError("visit_date_to не может быть раньше visit_date_from")
        return self


class ActionRequest(BaseModel):
    """Тело действия: комментарий и изменяемые поля, если они нужны."""

    model_config = ConfigDict(extra="forbid")

    comment: Comment | None = None
    visitor_name: Name | None = None
    visitor_document: Doc | None = None
    visitor_organization: Name | None = None
    purpose: Name | None = None
    access_zone: Zone | None = None
    visit_date_from: date | None = None
    visit_date_to: date | None = None
    badge_number: Badge | None = None


class PassRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: str
    created_at: datetime
    updated_at: datetime
    visitor_name: str
    visitor_document: str
    visitor_organization: str | None
    purpose: str
    access_zone: str
    visit_date_from: date
    visit_date_to: date
    host_name: str
    badge_number: str | None
    security_result: str
    document_result: str


class PassRequestList(BaseModel):
    items: list[PassRequestOut]
    total: int


class ActionsOut(BaseModel):
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime
