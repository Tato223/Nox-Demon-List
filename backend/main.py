from urllib.parse import urlencode
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import asynccontextmanager
from sqlmodel import delete, select, col
from backend.services import db_service, auth_service, level_service
from backend.services.db_service import SessionDep
from backend.modules.response_models import (
    ResponseModel,
    LevelCreate,
    UserCreate,
    UserResponse,
    AccessTokenResponseModel,
    UserUpdateUsername,
)
from backend.modules.tables import Level, User
from backend.services.auth_service import get_current_user
from backend.routers import levels, auth


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_service.create_db_and_tables()
    yield


app = FastAPI(root_path="/api/v1", lifespan=lifespan)

origins = ["*"]  # All origins for now

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- API ENDPOINTS ---------- #


@app.get("/")
async def root():
    return {"Status": "Nox List API is currently active!"}


app.include_router(auth.router)
app.include_router(levels.router)


@app.get("/users", response_model=ResponseModel[list[User]])
async def read_all_users(session: SessionDep):

    all_users = session.exec(select(User)).all()

    if all_users == []:
        raise HTTPException(404)

    return {"data": all_users}


@app.patch("/users", response_model=ResponseModel[UserResponse])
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


@app.delete("/users", status_code=204)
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
