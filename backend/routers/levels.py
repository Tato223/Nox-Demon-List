from fastapi import APIRouter, Depends, HTTPException, Query, Response
from ..services import level_service
from ..services.db_service import SessionDep
from ..modules.response_models import ResponseModel, LevelCreate
from ..modules.tables import Level, User
from ..services import db_service
from ..services.auth_service import get_current_user
from pydantic import ValidationError
from sqlmodel import SQLModel, select, delete, col

router = APIRouter(prefix="/levels", tags=["levels"])


@router.get("/", response_model=ResponseModel[list[Level]])
async def read_all_levels(session: SessionDep, limit=Query(default=50)):

    try:
        all_levels = level_service.get_all_levels(session, limit)
        return {"data": all_levels}

    except:
        raise HTTPException(status_code=404, detail="There are no levels to display")


@router.get("/{level_id}", response_model=ResponseModel[Level])
async def read_level_at_id(session: SessionDep, level_id: int):

    try:

        this_level = level_service.get_level_by_id(session, level_id)
        return {"data": this_level}

    except:
        raise HTTPException(
            status_code=404, detail=f"Level with ID {level_id} not found!"
        )


@router.get("/pos/{pos}", response_model=ResponseModel[Level])
async def read_level_at_pos(session: SessionDep, pos: int):

    this_level = level_service.get_level_by_pos(session, pos)
    if this_level is None:
        raise HTTPException(
            status_code=404, detail=f"Level at position {pos} not found!"
        )

    return {"data": this_level}


@router.post("/", response_model=ResponseModel[Level], status_code=201)
async def create_level(
    level: LevelCreate,
    session: SessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.permission_level < 50:
        raise HTTPException(status_code=401)

    try:

        # Find the lowest level on the list
        lowest_level = level_service.get_lowest_level(session)

        # Add to the bottom if position is not given
        if level.list_position is None and lowest_level:
            level.list_position = lowest_level.list_position + 1

        new_level_model = Level.model_validate(
            level, update={"list_position": level.list_position}
        )

        # Check if a level already exists at the new position
        level_at_pos = level_service.get_level_by_pos(
            session, new_level_model.list_position
        )

        if level_at_pos:

            affected_levels = level_service.get_affected_levels_post(
                session=session, pos=new_level_model.list_position
            )

            level_service.shift_down_levels(
                session=session,
                affected_levels=affected_levels,
            )

        session.add(new_level_model)
        db_service.save_changes(session, new_level_model)

        return {"data": new_level_model}

    except ValidationError:
        raise HTTPException(status_code=400, detail="Invalid level data provided.")


@router.patch("/{level_id}", response_model=ResponseModel[Level])
async def update_level_pos(
    session: SessionDep,
    level_id: int,
    current_user: User = Depends(get_current_user),
    new_pos: int = Query(ge=1, le=1000),
):

    this_level = level_service.get_level_by_id(session, level_id)

    if this_level is None:
        raise HTTPException(
            status_code=404, detail=f"Level with ID {level_id} not found!"
        )

    pos = this_level.list_position

    if new_pos == this_level.list_position:
        raise HTTPException(
            status_code=400, detail="New position is the same as the current position."
        )

    # Sets position to -1 temporarily to avoid unique constraint violation
    this_level.list_position = -1
    session.flush()

    # level moved up
    if new_pos < pos:
        affected_levels = level_service.get_affected_levels_reorder(
            session, pos, new_pos, move_levels_up=True
        )
        level_service.shift_down_levels(session, affected_levels)

    # Level moved down
    elif new_pos > pos:
        affected_levels = level_service.get_affected_levels_reorder(
            session, pos, new_pos, move_levels_up=False
        )
        level_service.shift_up_levels(session, affected_levels)

    this_level.list_position = new_pos
    db_service.save_changes(session, this_level)

    return {"data": this_level}


@router.delete("/{level_id}")
async def delete_level_at_id(
    session: SessionDep, level_id: int, current_user: User = Depends(get_current_user)
):

    if current_user.permission_level < 50:
        raise HTTPException(status_code=401)

    this_level = level_service.get_level_by_id(session, level_id)

    if not this_level:
        raise HTTPException(
            status_code=404, detail=f"Level with id {level_id} not found!"
        )

    original_pos = this_level.list_position
    this_level.list_position = -1

    affected_levels = session.exec(
        select(Level)
        .where(Level.list_position > original_pos)
        .order_by(col(Level.list_position).desc())
    ).all()

    level_service.shift_up_levels(session, affected_levels)

    session.delete(this_level)
    session.commit()

    return Response(status_code=204)


@router.delete("/")
async def delete_all_levels(
    session: SessionDep, current_user: User = Depends(get_current_user)
):

    if current_user.permission_level < 100:
        raise HTTPException(status_code=401)

    if current_user.user_id != 1:
        raise HTTPException(status_code=401)

    session.exec(delete(Level))
    session.commit()

    return Response(status_code=204)
