from typing import Annotated

from fastapi import Depends
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import config
from app.deps import get_current_user
from app.models import ROLE_DOCTOR, ROLE_PATIENT, ROLE_PHARMACY
from app.schemas import user_output

settings = config.get_settings()
data_engine_patient = create_engine(settings.patient_database_url, pool_pre_ping=True, echo=True)
data_session_maker_patient = sessionmaker(data_engine_patient, expire_on_commit=False)
data_engine_doctor = create_engine(settings.doctor_database_url, pool_pre_ping=True, echo=True)
data_session_maker_doctor = sessionmaker(data_engine_doctor, expire_on_commit=False)
data_engine_pharmacy = create_engine(settings.pharmacy_database_url, pool_pre_ping=True, echo=True)
data_session_maker_pharmacy = sessionmaker(data_engine_pharmacy, expire_on_commit=False)
audit_engine = create_engine(settings.audit_database_url, pool_pre_ping=True)
audit_session_maker = sessionmaker(audit_engine, expire_on_commit=False)

enginedict = {
    ROLE_PATIENT: data_session_maker_patient,
    ROLE_PHARMACY: data_session_maker_pharmacy,
    ROLE_DOCTOR: data_session_maker_doctor,
}

# https://fastapi.tiangolo.com/tutorial/dependencies/dependencies-with-yield/
# https://docs.sqlalchemy.org/en/21/orm/session_api.html#sqlalchemy.orm.Session


# could probably be combined into single one
def datasession(user: Annotated[user_output, Depends(get_current_user)]):
    with enginedict[user.role]() as session:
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
