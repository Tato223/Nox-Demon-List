from typing import Optional

from sqlmodel import SQLModel, Field, Relationship
from datetime import datetime


class User(SQLModel, table=True):
    user_id: int | None = Field(default=None, primary_key=True)
    discord_id: str | None = Field(unique=True, nullable=True)
    avatar_hash: str | None = Field(default=None, nullable=True)
    username: str = Field(unique=True)
    email: str = Field(unique=True)
    permission_level: int = Field(default=0, ge=0, le=100)

    records: Optional[list[Record]] = Relationship(back_populates="user")
    first_victories: Optional[list[Level]] = Relationship(
        back_populates="first_victor_object"
    )

    # Priority 0 = All users -> Submit records, read levels
    # Priority 30 = List Helpers -> Accept records
    # Priority 50 = List Moderators -> Modify list, edit Level details & position
    # Priority 100 = Owner (Me) -> Access all endpoints


class Record(SQLModel, table=True):
    record_id: int | None = Field(default=None, primary_key=True)
    level_id: int = Field(foreign_key="level.level_id", nullable=False)
    user_id: int = Field(foreign_key="user.user_id", nullable=False)
    completion_datetime: datetime = Field(nullable=False)
    video_link: str = Field(nullable=False, max_length=2048)
    accepted: bool = Field(default=False, nullable=False)

    level: Optional[Level] = Relationship(back_populates="records")
    user: Optional[User] = Relationship(back_populates="records")


class Level(SQLModel, table=True):
    level_id: int = Field(default=None, primary_key=True)
    level_name: str = Field(unique=True, index=True, nullable=False)
    creator: str = Field(nullable=False, max_length=255)
    first_victor: str = Field(nullable=False, max_length=255)
    first_victor_id: Optional[int] = Field(
        default=None, nullable=True, foreign_key="user.user_id"
    )
    completion_link: str = Field(nullable=False, max_length=2048)
    list_position: int = Field(unique=True, ge=1, le=1000, index=True)

    records: Optional[list["Record"]] = Relationship(back_populates="level")
    first_victor_object: Optional[User] = Relationship(back_populates="first_victories")
