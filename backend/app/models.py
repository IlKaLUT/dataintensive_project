# AI gave a lot of help to me with this
import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import JSON, DateTime, String, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLE_DOCTOR = "doctor"
ROLE_PATIENT = "patient"
ROLE_PHARMACY = "pharmacy"


# AI
class base(DeclarativeBase):
    pass


# AI
class AuditLog(base):
    __tablename__ = "access_log"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "audit"}

    seq: Mapped[int] = mapped_column(primary_key=True, server_default=text("unique_rowid()"))
    actor_id: Mapped[uuid.UUID | None]
    action: Mapped[str] = mapped_column(String)
    detail: Mapped[dict] = mapped_column(JSON)
    prev_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    entry_hash: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Me
class User(base):
    __tablename__ = "users"
    __table_args__: ClassVar[dict[str, str]] = {"schema": "app"}
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    email: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str] = mapped_column(String)
    role: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
