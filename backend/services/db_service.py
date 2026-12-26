from typing import Annotated
from fastapi.params import Depends
from fastapi import FastAPI
from sqlmodel import SQLModel, Session, create_engine
from backend.modules.tables import Level

sqlite_file_name = "nox_list_database.db"
sqlite_url = f"sqlite:///{sqlite_file_name}"

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


# Commit and refresh session
def save_changes(session: SessionDep, level: Level):
    session.commit()
    session.refresh(level)
    return level
