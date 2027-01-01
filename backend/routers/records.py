from fastapi import APIRouter, Depends
from backend.modules.response_models import RecordRead, RecordCreate
from backend.modules.tables import User
from backend.services import record_service, auth_service
from backend.services.db_service import SessionDep
from backend.services.auth_service import (
    get_current_user,
    get_current_user_permission_level,
)
from backend.modules.tables import Record
from sqlmodel import select

router = APIRouter(tags=["records"])

router.get("/", response_model=list[Record])


def get_all_records(session: SessionDep):
    return record_service.get_all_records(session)


@router.get("/level/{level_id}", response_model=list[Record])
def get_records_by_level(session: SessionDep, level_id: int):
    return record_service.get_records_by_level(session, level_id)


@router.get("/{record_id}", response_model=RecordRead)
def get_record_by_id(session: SessionDep, record_id: int):
    return record_service.get_record_by_id(session, record_id)


@router.get("/user/{user_id}", response_model=list[Record])
def get_records_by_user_id(session: SessionDep, user_id: int):
    return record_service.get_records_by_user_id(session, user_id)


@router.get("/user_name/{user_name}", response_model=list[Record])
def get_records_by_user_name(session: SessionDep, user_name: str):
    return record_service.get_records_by_user_name(session, user_name)


@router.get("/level_name/{level_name}", response_model=list[Record])
def get_records_by_level_name(session: SessionDep, level_name: str):
    return record_service.get_records_by_level_name(session, level_name)


@router.post("/", response_model=RecordRead)
def create_record(session: SessionDep, record: RecordCreate):
    return record_service.create_record(session, record)


@router.patch("/{record_id}", response_model=RecordRead)
def accept_record(session: SessionDep, current_user: User = Depends(get_current_user)):
    
