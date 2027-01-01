from backend.services.auth_service import get_current_user
from fastapi import Depends, Response
from backend.modules.response_models import RecordCreate
from backend.services.db_service import SessionDep
from backend.modules.tables import Record, User, Level
from sqlmodel import select


def get_all_records(session: SessionDep):
    return session.exec(select(Record)).all()


def get_record_by_id(session: SessionDep, record_id: int):
    return session.exec(select(Record).where(Record.record_id == record_id)).first()


def get_records_by_level(session: SessionDep, level_id: int):
    return session.exec(select(Record).where(Record.level_id == level_id)).all()


def get_records_by_user_id(session: SessionDep, user_id: int):
    return session.exec(select(Record).where(Record.user_id == user_id)).all()


def get_records_by_user_name(session: SessionDep, user_name: str):
    return session.exec(
        select(Record).where(
            Record.user_id == (select(User.user_id).where(User.username == user_name))
        )
    ).all()


def get_records_by_level_name(session: SessionDep, level_name: str):
    return session.exec(
        select(Record).where(
            Record.level_id
            == (select(Level.level_id).where(Level.level_name == level_name))
        )
    ).all()


def get_accepted_records_by_level(session: SessionDep, level_name: str):
    return session.exec(
        select(Record).where(
            Record.accepted == True
            and Record.level_id
            == (select(Level.level_id).where(Level.level_name == level_name))
        )
    ).all()


def accept_record(
    session: SessionDep, record_id: int, current_user: User = Depends(get_current_user)
):

    if not current_user.permission_level >= 50:
        return Response(
            content="Access Denied! You do not have permission to do that.",
            status_code=403,
        )

    record = session.exec(select(Record).where(Record.record_id == record_id)).first()
    if record:
        record.accepted = True
        session.add(record)
        session.commit()
        session.refresh(record)
    return record


def reject_record(session: SessionDep, record_id: int):
    record = session.exec(select(Record).where(Record.record_id == record_id)).first()
    if record:
        record.accepted = False
        session.add(record)
        session.commit()
        session.refresh(record)
    return record


def submit_record(session: SessionDep, record: RecordCreate):
    new_record = Record(**record.dict())
    new_record.accepted = False
    session.add(new_record)
    session.commit()
    session.refresh(new_record)
    return new_record
