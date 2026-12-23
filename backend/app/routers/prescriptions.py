from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Select, asc
from sqlalchemy.orm import Session

from app.audit import write, writewithtarget
from app.db import auditsession, datasession
from app.deps import get_current_user, require_role
from app.models import PRESCRIPTION_ACTIVE, ROLE_DOCTOR, Prescription, User
from app.schemas import prescription_create, prescription_out, user_output

prescription_router = APIRouter(prefix="/prescription", tags=["prescriptions"])


@prescription_router.post("/create", response_model=prescription_out)
def make_prescription(
    payload: prescription_create,
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))],
) -> prescription_out:
    writewithtarget(
        audit,
        user.id,
        "Prescription creation started",
        payload.patient_id,
        detail={"Drug": payload.drug_name, "Dose": payload.dosage, "refills": payload.refills_allowed},
    )
    if user.id == payload.patient_id:
        writewithtarget(
            audit,
            user.id,
            "Prescription creation failed, selfprescribing",
            payload.patient_id,
            detail={"Drug": payload.drug_name, "Dose": payload.dosage, "refills": payload.refills_allowed},
        )
        raise HTTPException(418)
    patient = db.scalar(Select(User).where(User.id == payload.patient_id))
    if patient:
        if payload.expires_at:
            prescription = Prescription(
                patient_id=payload.patient_id,
                doctor_id=user.id,
                drug_name=payload.drug_name,
                dosage=payload.dosage,
                quantity=payload.quantity,
                refills_allowed=payload.refills_allowed,
                expires_at=payload.expires_at,
                issued_at=datetime.now(),
                status=PRESCRIPTION_ACTIVE,
            )
        else:
            prescription = Prescription(
                patient_id=payload.patient_id,
                doctor_id=user.id,
                drug_name=payload.drug_name,
                dosage=payload.dosage,
                quantity=payload.quantity,
                refills_allowed=payload.refills_allowed,
                expires_at=datetime.now() + timedelta(days=365),
                issued_at=datetime.now(),
                status=PRESCRIPTION_ACTIVE,
            )
        db.add(prescription)
        db.flush()
        writewithtarget(
            audit,
            user.id,
            "Prescription creation completed",
            payload.patient_id,
            detail={"Drug": payload.drug_name, "Dose": payload.dosage, "refills": payload.refills_allowed},
        )
        return prescription_out.model_validate(prescription)
    else:
        write(
            audit,
            user.id,
            "Prescription creation failed, non-existing patient",
            detail={"Drug": payload.drug_name, "Dose": payload.dosage, "refills": payload.refills_allowed},
        )
        raise HTTPException(404)


@prescription_router.get("/mine", response_model=list[prescription_out])
def my_prescriptions(
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(get_current_user)],
) -> list[prescription_out]:
    write(audit, user.id, "Viewing own prescriptions", None)
    prescriptions = db.scalars(
        Select(Prescription).where(Prescription.patient_id == user.id).order_by(asc(Prescription.issued_at))
    ).all()
    if prescriptions:
        returnable = []
        for item in prescriptions:
            returnable.append(prescription_out.model_validate(item))
        return returnable
    else:
        return []


@prescription_router.get("/patient/{patient_id}", response_model=list[prescription_out])
def patients_prescriptions(
    patient_id,
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))],
) -> list[prescription_out]:
    try:
        _id = UUID(patient_id)
    except ValueError:
        raise HTTPException(400)

    writewithtarget(audit, user.id, "Viewing patients prescriptions", _id)
    prescriptions = db.scalars(
        Select(Prescription).where(Prescription.patient_id == _id).order_by(asc(Prescription.issued_at))
    ).all()
    if prescriptions:
        returnable = []
        for item in prescriptions:
            returnable.append(prescription_out.model_validate(item))
        return returnable
    else:
        return []


@prescription_router.get("/issued", response_model=list[prescription_out])
def issued_prescriptions(
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(require_role(ROLE_DOCTOR))],
) -> list[prescription_out]:
    write(audit, user.id, "Viewing own issued prescriptions", None)
    prescriptions = db.scalars(
        Select(Prescription).where(Prescription.doctor_id == user.id).order_by(asc(Prescription.issued_at))
    ).all()
    if prescriptions:
        returnable = []
        for item in prescriptions:
            returnable.append(prescription_out.model_validate(item))
        return returnable
    else:
        return []


@prescription_router.get("/{prescription_id}", response_model=prescription_out)
def prescription_info(
    prescription_id,
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(get_current_user)],
) -> prescription_out:
    try:
        _id = UUID(prescription_id)
    except ValueError:
        raise HTTPException(400)
    _user = db.scalar(Select(User).where(User.id == user.id))
    if _user.role == ROLE_DOCTOR:
        writewithtarget(audit, user.id, "Viewing prescription", _id)
        prescriptions = db.scalar(Select(Prescription).where(Prescription.id == _id))
        if prescriptions:
            return prescription_out.model_validate(prescriptions)
        else:
            raise HTTPException(404)
    else:
        writewithtarget(audit, user.id, "Viewing prescription", _id)
        prescriptions = db.scalar(
            Select(Prescription).where(Prescription.id == _id, Prescription.patient_id == _user.id)
        )
        if prescriptions:
            return prescription_out.model_validate(prescriptions)
        else:
            raise HTTPException(404)


@prescription_router.get("/fill", response_model=list[prescription_out])
def get_fillable_prescriptions() -> list[prescription_out]:
    raise HTTPException(418)
    # print("-------------------------AAAAAAAAAAAAAAAAAAAAAAA-----------------",flush=True)
    # write(audit, user.id, "Trying to look up fills", {"email": email})
    # if email:
    #     print("-------------------------BBBBBBBBBBBBBBBBBBBBBBBB-----------------",flush=True)
    #     _user = db.scalar(select(User).where(User.email == email.lower()))
    #     if _user:
    #         print("-------------------------CCCCCCCCCCCCCCCCCCCCCCCCCCc-----------------",flush=True)
    #         writewithtarget(audit, user.id, "looking up fills", _user.id)
    #         lista = db.scalars(
    #             select(Prescription).where(
    #                 Prescription.patient_id == _user.id,
    #                 Prescription.expires_at > datetime.now(),
    #                 Prescription.refills_used < Prescription.refills_allowed,
    #             )
    #         )
    #         return [prescription_out.model_validate(items) for items in lista]
    #     else:
    #         raise HTTPException(404)
    # else:
    #     raise HTTPException(404)
