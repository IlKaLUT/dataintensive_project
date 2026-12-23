# Ai gave me the basic descriptions and how to use the configdict
from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, StringConstraints


class register(BaseModel):
    # almost every guide said to use constr, replaced it as i noticed that they have been depreciated: https://pydantic.dev/docs/validation/2.6/api/pydantic/types/#pydantic.types.constr
    name: Annotated[str, StringConstraints(min_length=3, max_length=50)]
    email: EmailStr
    password: Annotated[str, StringConstraints(min_length=8, max_length=64)]
    model_config = ConfigDict(extra="forbid")


class login(BaseModel):
    email: EmailStr
    password: str
    model_config = ConfigDict(extra="forbid")


class token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    model_config = ConfigDict(extra="forbid")


class user_output(BaseModel):
    id: UUID
    name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class refill_out(BaseModel):
    id: UUID
    prescription_id: UUID
    refill_number: int
    dispensed_at: datetime
    dispensed_by: UUID
    model_config = ConfigDict(from_attributes=True)


class prescription_create(BaseModel):
    patient_id: UUID
    drug_name: str
    dosage: str
    refills_allowed: int
    quantity: int
    expires_at: datetime | None = None
    model_config = ConfigDict(extra="forbid")


class prescription_out(BaseModel):
    id: UUID
    patient_id: UUID
    doctor_id: UUID
    doctor_name: str
    drug_name: str
    dosage: str
    quantity: int
    refills_allowed: int
    refills_used: int
    status: str
    issued_at: datetime
    expires_at: datetime
    model_config = ConfigDict(extra="forbid", from_attributes=True)
