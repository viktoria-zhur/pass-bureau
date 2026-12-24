"""HTTP API «Бюро пропусков»."""
import uuid
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.db import get_session
from app.errors import AppError, Forbidden, NotFound, Unprocessable
from app.models import History, PassRequest, number_seq
from app.schemas import (
    ActionRequest,
    ActionsOut,
    HistoryOut,
    PassRequestCreate,
    PassRequestList,
    PassRequestOut,
)
from app.states import state_for

app = FastAPI(title="Бюро пропусков", version="1.0.0")

PREFIX = "/api/v1/pass-requests"
ROLES = ("host", "bureau", "security", "system")

Db = Annotated[Session, Depends(get_session)]
Role = Annotated[str, Header(alias="X-Role")]
Actor = Annotated[str, Header(alias="X-Actor", min_length=1, max_length=200)]
Status = Literal[
    "draft", "on_review", "revision", "on_check", "on_approval",
    "approved", "issued", "completed", "rejected", "expired", "cancelled",
]


def error(status_code: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": code, "detail": detail})


@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError):
    return error(exc.status_code, exc.code, exc.detail)


@app.exception_handler(RequestValidationError)
def handle_validation(request: Request, exc: RequestValidationError):
    detail = "; ".join(
        f"{'.'.join(str(part) for part in e['loc'])}: {e['msg']}" for e in exc.errors()
    )
    return error(422, "validation_error", detail)


@app.exception_handler(HTTPException)
def handle_http(request: Request, exc: HTTPException):
    return error(exc.status_code, "http_error", str(exc.detail))


def check_role(role: str) -> None:
    if role not in ROLES:
        raise Forbidden(f"Неизвестная роль '{role}'")


def get_or_404(db: Session, item_id: uuid.UUID, lock: bool = False) -> PassRequest:
    item = db.get(PassRequest, item_id, with_for_update=lock)
    if item is None:
        raise NotFound(f"Заявка {item_id} не найдена")
    return item


@app.post(PREFIX, status_code=201, response_model=PassRequestOut)
def create(body: PassRequestCreate, db: Db, role: Role, actor: Actor):
    check_role(role)
    if role != "host":
        raise Forbidden("Создать заявку может только принимающий сотрудник (host)")
    with db.begin():
        number = db.scalar(select(number_seq.next_value()))
        item = PassRequest(
            number=f"PASS-{date.today().year}-{number:06d}",
            status="draft",
            host_name=actor,
            **body.model_dump(),
        )
        db.add(item)
        db.flush()
        db.add(History(pass_request_id=item.id, action="create", from_status=None,
                       to_status=item.status, actor_role=role, actor=actor))
        db.flush()
        db.refresh(item)
    return item


@app.get(PREFIX, response_model=PassRequestList)
def list_items(
    db: Db,
    status: Annotated[list[Status] | None, Query()] = None,
    created_from: date | None = None,
    created_to: date | None = None,
    access_zone: Literal["general", "restricted"] | None = None,
    visitor_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    filters = []
    if status:
        filters.append(PassRequest.status.in_(status))
    if created_from:
        filters.append(func.date(PassRequest.created_at) >= created_from)
    if created_to:
        filters.append(func.date(PassRequest.created_at) <= created_to)
    if access_zone:
        filters.append(PassRequest.access_zone == access_zone)
    if visitor_name:
        filters.append(PassRequest.visitor_name.icontains(visitor_name, autoescape=True))
    total = db.scalar(select(func.count()).select_from(PassRequest).where(*filters))
    items = db.scalars(
        select(PassRequest).where(*filters)
        .order_by(PassRequest.created_at.desc()).limit(limit).offset(offset)
    ).all()
    return {"items": items, "total": total}


@app.get(PREFIX + "/{item_id}", response_model=PassRequestOut)
def get_one(item_id: uuid.UUID, db: Db):
    return get_or_404(db, item_id)


@app.get(PREFIX + "/{item_id}/actions", response_model=ActionsOut)
def actions(item_id: uuid.UUID, db: Db, role: Role):
    check_role(role)
    item = get_or_404(db, item_id)
    return {"actions": state_for(item.status).available(item, role)}


@app.post(PREFIX + "/{item_id}/actions/{action}", response_model=PassRequestOut)
def perform(
    item_id: uuid.UUID, action: str, db: Db, role: Role, actor: Actor,
    body: ActionRequest | None = None,
):
    check_role(role)
    data = body or ActionRequest()
    with db.begin():  # одна транзакция: поля, статус и история
        item = get_or_404(db, item_id, lock=True)
        before = item.status
        state_for(before).handle(item, action, role, data)
        if item.visit_date_to < item.visit_date_from:
            raise Unprocessable("visit_date_to не может быть раньше visit_date_from")
        item.updated_at = func.clock_timestamp()
        db.add(History(pass_request_id=item.id, action=action, from_status=before,
                       to_status=item.status, actor_role=role, actor=actor,
                       comment=data.comment))
        db.flush()
        db.refresh(item)
    return item


@app.get(PREFIX + "/{item_id}/history", response_model=list[HistoryOut])
def history(item_id: uuid.UUID, db: Db):
    get_or_404(db, item_id)
    return db.scalars(
        select(History).where(History.pass_request_id == item_id).order_by(History.id)
    ).all()


@app.get("/health")
def health(db: Db):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return error(503, "db_unavailable", "База данных недоступна")
    return {"status": "ok", "db": "ok"}
