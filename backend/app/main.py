from typing import Annotated

from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import auditsession, datasession
from app.routers.auth import router

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
app = FastAPI()
app.include_router(router)


@app.get("/api/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return {"status": "healthy", "ok": True}
    except Exception as e:  # noqa: BLE001
        return {"status": "unhealthy", "error": str(e)}


@app.get("/api/test")
def test_db_connection():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT current_user()")).scalar()
            return {"status": "success", "current_user": result}
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "error": str(e)}


@app.get("/api/testdbs")
def testdbs(audit: Annotated[Session, Depends(auditsession)], data: Annotated[Session, Depends(datasession)]):
    result2 = data.query(text("SELECT 1;"))
    result = audit.execute(text("SELECT * FROM app.users;")).scalars().all()
    return {"audit_result": result, "data_result": result2}
