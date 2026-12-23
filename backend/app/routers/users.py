from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Select
from sqlalchemy.orm import Session

from app.db import datasession
from app.deps import require_role
from app.models import ROLE_DOCTOR, User
from app.schemas import user_output

user_router = APIRouter(prefix="/users", tags=["Users"])


# GETS user from email address, requires role of doctor, email comes from request path, ?email=emailaddress, db gets the current roles db returns user json
@user_router.get("/lookup", response_model=user_output)
def get_user(
    email: str,
    db: Annotated[Session, Depends(datasession)],
    user: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))],
) -> user_output:
    patient = db.scalar(Select(User).where(User.email == email.lower()))
    if patient:
        return user_output.model_validate(patient)
    else:
        raise HTTPException(404)
