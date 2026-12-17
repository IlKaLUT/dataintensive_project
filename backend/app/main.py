import os

from fastapi import FastAPI
from sqlalchemy import create_engine, text

engine = create_engine(os.environ.get("DATABASE_URL"), pool_pre_ping=True)
app = FastAPI()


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
