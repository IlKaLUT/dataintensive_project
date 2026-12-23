import logging
import time
from traceback import format_exc
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.deps import auth_datasession, get_current_user, require_role
from app.models import ROLE_DOCTOR
from app.request_logging import setup_logging
from app.routers.auth import router
from app.routers.prescriptions import prescription_router
from app.routers.users import user_router
from app.schemas import user_output

setup_logging()
logger = logging.getLogger(__name__)

app = FastAPI()
app.include_router(router)
app.include_router(prescription_router)
app.include_router(user_router)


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
def health_check(auth: Annotated[Session, Depends(auth_datasession)]):
    try:
        auth.execute(text("SELECT 1"))
        return {"status": "healthy", "ok": True}
    except Exception as e:  # noqa: BLE001
        return {"status": "unhealthy", "error": str(e)}


@app.get("/api/debug/me")
def testfunction(user_: Annotated[user_output, Depends(get_current_user)]):
    return user_.name


@app.get("/api/debug/gate")
def testfunction2(user_: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))]):
    return user_.role
