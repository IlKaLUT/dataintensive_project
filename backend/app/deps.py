from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.db import datasession
from app.models import User
from app.schemas import user_output
from app.security import TokenException, decode_access_token

# https://fastapi.tiangolo.com/tutorial/security/simple-oauth2/#oauth2passwordrequestform
bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")


def get_current_user(
    _token: Annotated[str, Depends(bearer)], db: Annotated[Session, Depends(datasession)]
) -> user_output:
    try:
        # print("decoding")
        decoded = decode_access_token(_token)
        # print("decoded")
    except TokenException:
        raise HTTPException(401)
    try:
        # print("uid")
        uid = UUID(decoded["sub"])
        # print("uided")
    except Exception:  # noqa: BLE001
        raise HTTPException(401)
    try:
        # print("Running query")
        user = db.query(User).where(User.id == uid.hex)
        # print("query done")
        user = user.scalar()
        # print("found user")
        return user_output(id=str(user.id), name=user.name, email=user.email, role=user.role)
    except Exception:  # noqa: BLE001
        # print(e)
        raise HTTPException(401)


def require_role(*roles):
    def checker(User: Annotated[user_output, Depends(get_current_user)]):
        if User.role in roles:
            return User
        else:
            raise HTTPException(403, detail="Insufficient role")

    return checker
