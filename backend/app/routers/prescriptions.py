from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import Select, asc
from sqlalchemy.orm import Session

from app.audit import write, writewithtarget
from app.db import auditsession, datasession
from app.deps import get_current_user, require_role
from app.models import (
    PRESCRIPTION_ACTIVE,
    PRESCRIPTION_COMPLETED,
    ROLE_DOCTOR,
    ROLE_PHARMACY,
    Prescription,
    Refills,
    User,
)
from app.schemas import prescription_create, prescription_out, refill_out, user_output

prescription_router = APIRouter(prefix="/prescription", tags=["prescriptions"])


# AI adds doctors name to the model, as it was added later
def make_prescription_out(
    prescription: Prescription,
    doctor_name: str,
) -> prescription_out:
    data = {column.key: getattr(prescription, column.key) for column in Prescription.__table__.columns}
    data["doctor_name"] = doctor_name
    return prescription_out.model_validate(data)


# allows doctors to create prescriptions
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
        return make_prescription_out(prescription, user.name)
    else:
        write(
            audit,
            user.id,
            "Prescription creation failed, non-existing patient",
            detail={"Drug": payload.drug_name, "Dose": payload.dosage, "refills": payload.refills_allowed},
        )
        raise HTTPException(404)


# returns the logged in users prescription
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
            doctor = db.scalar(Select(User).where(User.id == Prescription.doctor_id))
            returnable.append(make_prescription_out(item, doctor.name))
        return returnable
    else:
        return []


# allows doctors to get users all prescriptions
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
            doctor = db.scalar(Select(User).where(User.id == Prescription.doctor_id))
            returnable.append(make_prescription_out(item, doctor.name))
        return returnable
    else:
        return []


# gets prescriptions the doctor has issued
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
            doctor = db.scalar(Select(User).where(User.id == Prescription.doctor_id))
            returnable.append(make_prescription_out(item, doctor.name))
        return returnable
    else:
        return []


# allows pharmacies to dispense, is protected against same time dispenses
@prescription_router.post("/{prescription_id}/dispense", response_model=refill_out)
def dispense_prescription(
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(require_role(ROLE_PHARMACY))],
    prescription_id: str,
) -> refill_out:
    write(audit, user.id, "tries dispensing", {})
    try:
        uid = UUID(prescription_id)
    except ValueError:
        raise HTTPException(404)
    prescription = db.scalar(
        Select(Prescription).where(
            Prescription.id == uid,
            Prescription.expires_at > datetime.now(),
            Prescription.refills_allowed > Prescription.refills_used,
        )
    )
    if prescription:
        refill_number = prescription.refills_used + 1
        refill = Refills()
        refill.refill_number = refill_number
        refill.dispensed_at = datetime.now()
        refill.dispensed_by = user.id
        refill.prescription_id = prescription.id
        if refill_number == prescription.refills_allowed:
            prescription.status = PRESCRIPTION_COMPLETED
        prescription.refills_used = refill_number
        db.add(refill)
        db.flush()
        return refill_out.model_validate(refill)
    else:
        raise HTTPException(409)


# gets fillable presprictions from email
@prescription_router.get("/fill", response_model=list[prescription_out])
def get_fillable_prescriptions(
    db: Annotated[Session, Depends(datasession)],
    audit: Annotated[Session, Depends(auditsession)],
    user: Annotated[user_output, Depends(require_role(ROLE_PHARMACY))],
    email: str,
) -> list[prescription_out]:
    write(audit, user.id, "Trying to look up fills", {"email": email})
    if email:
        _user = db.scalar(Select(User).where(User.email == email.lower()))
        if _user:
            writewithtarget(audit, user.id, "looking up fills", _user.id)
            lista = db.scalars(
                Select(Prescription).where(
                    Prescription.patient_id == _user.id,
                    Prescription.expires_at > datetime.now(),
                    Prescription.refills_used < Prescription.refills_allowed,
                )
            )
            returnable = []
            for item in lista:
                doctor = db.scalar(Select(User).where(User.id == Prescription.doctor_id))
                returnable.append(make_prescription_out(item, doctor.name))
            return returnable
        else:
            raise HTTPException(404)
    else:
        raise HTTPException(404)


# gets info about one prescription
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
            doctor = db.scalar(Select(User).where(User.id == prescriptions.doctor_id))
            return make_prescription_out(prescriptions, doctor.name)
        else:
            raise HTTPException(404)
    else:
        writewithtarget(audit, user.id, "Viewing prescription", _id)
        prescriptions = db.scalar(
            Select(Prescription).where(Prescription.id == _id, Prescription.patient_id == _user.id)
        )
        if prescriptions:
            doctor = db.scalar(Select(User).where(User.id == prescriptions.doctor_id))
            return make_prescription_out(prescriptions, doctor.name)
        else:
            raise HTTPException(404)
