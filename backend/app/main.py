import logging
import time
from traceback import format_exc
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import auditsession, datasession
from app.deps import get_current_user, require_role
from app.models import ROLE_DOCTOR
from app.request_logging import setup_logging
from app.routers.auth import router
from app.routers.prescriptions import prescription_router
from app.schemas import user_output

setup_logging()
logger = logging.getLogger(__name__)

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
app = FastAPI()
app.include_router(router)
app.include_router(prescription_router)


@app.middleware("http")
async def requestlogger(request, call_next):
    rid = str(uuid4())
    request.state.request_id = rid
    stime = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration = round((time.perf_counter() - stime) * 1000, 2)

        logger.info(
            "request",
            extra={
                "request_id": rid,
                "method": request.method,
                "path": request.url.path,
                "status": 500,
                "duration": duration,
                "exception": format_exc(),
            },
        )
        raise

    duration = round((time.perf_counter() - stime) * 1000, 2)
    logger.info(
        "request",
        extra={
            "request_id": rid,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration": duration,
        },
    )
    response.headers["X-Request-ID"] = rid
    return response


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
    result = audit.execute(text("SELECT 1;")).scalars().all()
    return {"audit_result": result, "data_result": result2}


@app.get("/api/debug/me")
def testfunction(user_: Annotated[user_output, Depends(get_current_user)]):
    return user_.name


@app.get("/api/debug/gate")
def testfunction2(user_: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))]):
    return user_.role
