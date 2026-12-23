# AI gave a lot of help to me with this
import uuid
from datetime import datetime
from typing import ClassVar

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Integer, String, UniqueConstraint, func, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

ROLE_DOCTOR = "doctor"
ROLE_PATIENT = "patient"
ROLE_PHARMACY = "pharmacy"

SCHEMA_AUDIT = "audit"
SCHEMA_APP = "app"

TABLE_USERS = "users"
TABLE_PRESCRIPTIONS = "prescriptions"
TABLE_ACCESS_LOG = "access_log"
TABLE_REFILSS = "refills"

PRESCRIPTION_ACTIVE = "active"
PRESCRIPTION_CANCELLED = "cancelled"
PRESCRIPTION_EXPIRED = "expired"
PRESCRIPTION_COMPLETED = "completed"


# AI
class base(DeclarativeBase):
    pass


# AI
class AuditLog(base):
    __tablename__ = TABLE_ACCESS_LOG
    __table_args__: ClassVar[dict[str, str]] = {"schema": SCHEMA_AUDIT}

    seq: Mapped[int] = mapped_column(primary_key=True, server_default=text("unique_rowid()"))
    actor_id: Mapped[uuid.UUID | None]
    action: Mapped[str] = mapped_column(String)
    detail: Mapped[dict] = mapped_column(JSON)
    target_patient: Mapped[uuid.UUID | None]
    prev_hash: Mapped[str | None] = mapped_column(String, nullable=True)
    entry_hash: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Me
class User(base):
    __tablename__ = TABLE_USERS
    __table_args__: ClassVar[dict[str, str]] = {"schema": SCHEMA_APP}

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    email: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str] = mapped_column(String)
    role: Mapped[str] = mapped_column(String)
    name: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Prescription(base):
    __tablename__ = TABLE_PRESCRIPTIONS
    # AI GAVE ME THE CHECK CONSTRAINT
    __table_args__ = (
        CheckConstraint("refills_allowed >=0"),
        CheckConstraint("refills_used >= 0 AND refills_used <= refills_allowed"),
        {"schema": SCHEMA_APP},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    doctor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA_APP}.{TABLE_USERS}.id"))
    patient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA_APP}.{TABLE_USERS}.id"))
    drug_name: Mapped[str] = mapped_column(String)
    dosage: Mapped[str] = mapped_column(String)
    quantity: Mapped[int] = mapped_column(Integer)
    refills_allowed: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    refills_used: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    status: Mapped[str] = mapped_column(String)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Refills(base):
    __tablename__ = TABLE_REFILSS
    # ai again gave me uniqueconstraint
    __table_args__ = (
        CheckConstraint("refill_number >= 1"),
        UniqueConstraint("prescription_id", "refill_number"),
        {"schema": SCHEMA_APP},
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))
    prescription_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA_APP}.{TABLE_PRESCRIPTIONS}.id"))
    refill_number: Mapped[int] = mapped_column(Integer)
    dispensed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    dispensed_by: Mapped[uuid.UUID] = mapped_column(ForeignKey(f"{SCHEMA_APP}.{TABLE_USERS}.id"))
