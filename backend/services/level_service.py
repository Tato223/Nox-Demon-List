from sqlmodel import SQLModel, select, col
from typing import Sequence
from ..modules.tables import Level
from ..services.db_service import SessionDep


def get_level_by_pos(session: SessionDep, pos: int):
    this_level = session.exec(select(Level).where(Level.list_position == pos)).first()
    return this_level


def get_level_by_id(session: SessionDep, level_id: int):
    this_level = session.get(Level, level_id)
    return this_level


def get_all_levels(session: SessionDep, limit):
    all_levels = session.exec(
        select(Level)
        .where(Level.list_position <= limit)
        .order_by(col(Level.list_position))
    ).all()
    return all_levels


def get_lowest_level(session: SessionDep) -> Level | None:
    lowest_level = session.exec(
        select(Level).order_by(col(Level.list_position).desc())
    ).first()
    return lowest_level


# Grabs all levels that will be affected by the position change when creating a new level
def get_affected_levels_post(session: SessionDep, pos: int):

    affected_levels = session.exec(
        select(Level)
        .where(Level.list_position >= pos)
        .order_by(col(Level.list_position).desc())
    ).all()

    return affected_levels


# Affected levels between new and old position, for reordering existing levels
def get_affected_levels_reorder(
    session: SessionDep, pos: int, new_pos: int, move_levels_up: bool
):

    if move_levels_up:
        affected_levels = session.exec(
            select(Level)
            .where(Level.list_position >= new_pos, Level.list_position < pos)
            .order_by(col(Level.list_position))
        ).all()

    else:
        affected_levels = session.exec(
            select(Level)
            .where(Level.list_position <= new_pos, Level.list_position > pos)
            .order_by(col(Level.list_position).desc())
        ).all()

    return affected_levels


# Finds all levels above the new position and shifts each level down the list by 1
# sets the new level's position to the new position
def shift_down_levels(session: SessionDep, affected_levels: Sequence[Level]):

    for lev in affected_levels:
        lev.list_position += 1
        session.flush()


# Finds all levels between the new position and the current position
# shifts each level up the list by 1 before setting the new level's position to the new position
def shift_up_levels(session: SessionDep, affected_levels: Sequence[Level]):

    for lev in affected_levels:
        lev.list_position -= 1
        session.flush()
