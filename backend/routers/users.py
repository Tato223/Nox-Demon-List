from fastapi import APIRouter

from backend.modules.tables import User
from ..services.db_service import SessionDep
from ..modules.response_models import ResponseModel, UserResponse, UserUpdateUsername
from ..modules.tables import User
from ..services.auth_service import get_current_user
from fastapi import Depends, HTTPException
from sqlmodel import select

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/users", response_model=ResponseModel[list[User]])
async def read_all_users(session: SessionDep):

    all_users = session.exec(select(User)).all()

    if all_users == []:
        raise HTTPException(404)

    return {"data": all_users}


@router.patch("/users", response_model=ResponseModel[UserResponse])
async def update_username(
    session: SessionDep,
    user: UserUpdateUsername,
    user_id: int,
    current_user: User = Depends(get_current_user),
):

    this_user = session.get(User, user_id)

    if this_user is None:
        raise HTTPException(
            status_code=404, detail=f"User with ID {user_id} not found!"
        )

    if this_user != current_user:
        raise HTTPException(status_code=409, detail="Invalid credentials")

    this_user.username = user.username
    session.commit()
    return {"data": this_user}


@router.delete("/users", status_code=204)
async def delete_user_at_id(
    session: SessionDep, user_id: int, current_user: User = Depends(get_current_user)
):

    if current_user.permission_level < 100:
        raise HTTPException(status_code=401)

    if current_user.user_id != 1:
        raise HTTPException(status_code=401)

    this_user = session.exec(select(User).where(User.user_id == user_id)).first()

    if this_user is not None:
        session.delete(this_user)
        session.commit()

    else:
        raise HTTPException(404, "User not found!")
