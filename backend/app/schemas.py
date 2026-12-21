# Ai gave me the basic descriptions and how to use the configdict

from typing import Annotated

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
    id: str
    name: str
    email: EmailStr
    role: str
    model_config = ConfigDict(extra="forbid")
