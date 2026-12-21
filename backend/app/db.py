from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import config

settings = config.get_settings()
data_engine = create_engine(settings.database_url, pool_pre_ping=True, echo=True)
data_session_maker = sessionmaker(data_engine, expire_on_commit=False)
audit_engine = create_engine(settings.audit_database_url, pool_pre_ping=True)
audit_session_maker = sessionmaker(audit_engine, expire_on_commit=False)

# https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
# https://docs.sqlalchemy.org/en/21/orm/session_api.html#sqlalchemy.orm.Session


# could probably be combined into single one
def datasession():
    with data_session_maker() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def auditsession():
    with audit_session_maker() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
