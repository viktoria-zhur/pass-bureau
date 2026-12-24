"""Таблицы БД: заявка на пропуск и история действий."""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Sequence,
    String,
    Text,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

STATUSES = (
    "draft", "on_review", "revision", "on_check", "on_approval",
    "approved", "issued", "completed", "rejected", "expired", "cancelled",
)
ZONES = ("general", "restricted")
RESULTS = ("pending", "passed", "failed")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Base(DeclarativeBase):
    pass


number_seq = Sequence("pass_number_seq", metadata=Base.metadata)


class PassRequest(Base):
    __tablename__ = "pass_requests"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="ck_status"),
        CheckConstraint(_in("access_zone", ZONES), name="ck_zone"),
        CheckConstraint(_in("security_result", RESULTS), name="ck_security"),
        CheckConstraint(_in("document_result", RESULTS), name="ck_document"),
        CheckConstraint("visit_date_to >= visit_date_from", name="ck_dates"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(32), unique=True)
    status: Mapped[str] = mapped_column(String(20), index=True, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    visitor_name: Mapped[str] = mapped_column(String(200))
    visitor_document: Mapped[str] = mapped_column(String(100))
    visitor_organization: Mapped[str | None] = mapped_column(String(200))
    purpose: Mapped[str] = mapped_column(Text)
    access_zone: Mapped[str] = mapped_column(String(20))
    visit_date_from: Mapped[date]
    visit_date_to: Mapped[date]
    host_name: Mapped[str] = mapped_column(String(200))
    badge_number: Mapped[str | None] = mapped_column(String(50))
    security_result: Mapped[str] = mapped_column(String(10), default="pending")
    document_result: Mapped[str] = mapped_column(String(10), default="pending")


class History(Base):
    __tablename__ = "pass_request_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    pass_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pass_requests.id"), index=True)
    action: Mapped[str] = mapped_column(String(40))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20))
    actor_role: Mapped[str] = mapped_column(String(20))
    actor: Mapped[str] = mapped_column(String(200))
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.clock_timestamp()
    )
