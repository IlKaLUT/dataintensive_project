# AI gave me the description, lrucache and settingsconfigdict
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    user_database_url: str
    patient_database_url: str
    doctor_database_url: str
    pharmacy_database_url: str
    audit_database_url: str
    jwt_secret: str
    jwt_expire_minutes: int = 30
    model_config = SettingsConfigDict(env_file="app/.env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
