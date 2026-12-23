from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app import config
from app.models import User
from app.schemas import user_output
from app.security import TokenException, decode_access_token

# https://fastapi.tiangolo.com/tutorial/security/simple-oauth2/#oauth2passwordrequestform
bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")

settings = config.get_settings()
data_engine_user = create_engine(settings.user_database_url, pool_pre_ping=True, echo=True)
data_session_maker_user = sessionmaker(data_engine_user, expire_on_commit=False)


def auth_datasession():
    with data_session_maker_user() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def get_current_user(
    _token: Annotated[str, Depends(bearer)], db: Annotated[Session, Depends(auth_datasession)]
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
    except Exception:  # noqa: BLE001
        # print(e)
        raise HTTPException(401)
    return user_output.model_validate(user)


def require_role(*roles):
    def checker(User: Annotated[user_output, Depends(get_current_user)]):
        if User.role in roles:
            return User
        else:
            raise HTTPException(403, detail="Insufficient role")

    return checker
