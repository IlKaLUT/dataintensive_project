### Written by me based on ai given advice

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher, exceptions

from app import config

# originally in each function, but moved to global scope to avoid creating a new instance every time, on suggestion from ai
ph = PasswordHasher()


# written by me
def hash_password(password: str) -> str:
    return ph.hash(password)


# written by me
def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return ph.verify(hashed_password, password)
    except exceptions.VerifyMismatchError:
        return False


# AI gave this to me, a way to "mask" the exceptions so that the rest of the stack dont have to import jwt exceptions
class TokenException(Exception):
    pass


# based on the https://pyjwt.readthedocs.io/en/latest/usage.html and ai gave me what fields i should atleast use. some modifications made by me, for example the exp was originally 6h
def create_access_token(User: str, role: str) -> str:
    data = {
        "sub": User,
        "role": role,
        "exp": datetime.now(UTC) + timedelta(minutes=config.get_settings().jwt_expire_minutes),
        "iat": datetime.now(UTC),
    }
    return jwt.encode(data, config.get_settings().jwt_secret, algorithm="HS256")


# decode by me, based on the suggestion of ai added the exceptions
def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, config.get_settings().jwt_secret, algorithms=["HS256"])
        return payload
    except jwt.ExpiredSignatureError as e:
        raise TokenException("Token has expired") from e
    except jwt.InvalidTokenError as e:
        raise TokenException("Invalid token") from e
