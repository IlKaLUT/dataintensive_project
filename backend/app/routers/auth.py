from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import Select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.audit import write
from app.db import auditsession
from app.deps import auth_datasession
from app.models import ROLE_PATIENT, User
from app.schemas import login, register, token
from app.security import create_access_token, hash_password, verify_password

# ai gave me this router and call
router = APIRouter(prefix="/auth", tags=["auth"])

Dummyhash = hash_password(
    "ReallyLongNotBeliavablePassword_dsfhfiudaufguaedfluyikgfröiouqtg3öu1hy138oirytueoiqöghc97iawyd83qpö0ogf97öilpatcg0oöqe8td798iq3wgcoöedtygcqa98oöefdtgqö980o3trgö19q0tgfö9o8eqgc"
)
ratelimitdict = {}
maxAttempts = 5
timelimitseconds = 300


# responsible for registering
@router.post("/register", response_model=token)
def register_user(
    payload: register,
    db: Annotated[Session, Depends(auth_datasession)],
    audit: Annotated[Session, Depends(auditsession)],
) -> token:
    # this was written by me
    write(audit, None, "Registration attempt", {"email": payload.email, "Name": payload.name})
    email = payload.email.lower()
    result = db.execute(Select(User).where(User.email == email)).scalar()
    if result:
        write(audit, None, "Registration failed, email in use already", {"email": payload.email, "Name": payload.name})
        raise HTTPException(status_code=409, detail="Email already registered")
    try:
        user = User(email=email, password_hash=hash_password(payload.password), role=ROLE_PATIENT, name=payload.name)
        db.add(user)
        db.flush()
    except IntegrityError:
        write(audit, None, "Registration failed, email in use already", {"email": payload.email, "Name": payload.name})
        raise HTTPException(status_code=409, detail="Email already registered")
    write(audit, user.id, "User created", {"email": payload.email, "Name": payload.name})
    return token(access_token=create_access_token(str(user.id), ROLE_PATIENT))


# responsible for json login (normal login)
@router.post("/login", response_model=token)
def login_user(
    payload: login,
    request: Request,
    db: Annotated[Session, Depends(auth_datasession)],
    audit: Annotated[Session, Depends(auditsession)],
) -> token:
    # ai suggested that i save the timestamp of first attempt and then keep log of how many attempts, i believe this is better though more computationally expensive
    return _login_handler(payload.email, payload.password, db, audit, request)


# responsible for Oauth2 login (docs)
@router.post("/token", response_model=token)
def login_token(
    payload: Annotated[OAuth2PasswordRequestForm, Depends(OAuth2PasswordRequestForm)],
    request: Request,
    db: Annotated[Session, Depends(auth_datasession)],
    audit: Annotated[Session, Depends(auditsession)],
) -> token:
    return _login_handler(payload.username, payload.password, db, audit, request)


# actually checks the login info
def _login_handler(email: str, password: str, db: Session, audit: Session, request) -> token:
    email = email.lower()
    if email in ratelimitdict:
        for x in ratelimitdict[email]:
            if x - datetime.now() < -timedelta(seconds=300):
                ratelimitdict.popitem(x)
            if ratelimitdict[email]:
                if len(ratelimitdict[email]) >= 5:
                    raise HTTPException(429)
                ratelimitdict[email].append(datetime.now())
            else:
                ratelimitdict[email] = [datetime.now()]
    else:
        ratelimitdict[email] = [datetime.now()]
    result = db.execute(Select(User).where(User.email == email)).scalar_one_or_none()
    if result:
        if verify_password(password, str(result.password_hash)):
            write(audit, str(result.id), "login", detail={"ip": request.client.host, "role": result.role})
            ratelimitdict.pop(email)
            return token(access_token=create_access_token(str(result.id), result.role))
        else:
            write(
                audit,
                str(result.id),
                "Failed login, password",
                detail={"ip": request.client.host, "email": email, "role": result.role},
            )
            raise HTTPException(401, "Invalid Credentials")
    else:
        verify_password(password, Dummyhash)
        write(audit, None, "Failed login, email", detail={"ip": request.client.host, "email": email})
        raise HTTPException(401, "Invalid Credentials")
