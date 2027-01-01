from typing import Annotated
from fastapi.params import Depends
from sqlmodel import SQLModel, Session, create_engine
from ..modules.tables import Level
import os
from dotenv import load_dotenv

load_dotenv()

sqlite_file_name = os.environ["SQLITE_FILE_NAME"]
sqlite_url = f"sqlite:///{sqlite_file_name}"

connect_args = {"check_same_thread": False}
engine = create_engine(sqlite_url, connect_args=connect_args)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def save_changes(session: SessionDep, level: Level):
    session.commit()
    session.refresh(level)
    return level
