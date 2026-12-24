import secrets
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.concurrency import asynccontextmanager
from fastapi.responses import RedirectResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
import httpx
from sqlmodel import SQLModel, Session, delete, select, create_engine, col
from typing import Annotated, Sequence
from pydantic import ValidationError
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from modules.response_models import (
    ResponseModel,
    LevelCreate,
    UserCreate,
    UserResponse,
    AccessTokenResponseModel,
    UserUpdateUsername,
)
from modules.tables import Level, User
import bcrypt
from dotenv import load_dotenv
import os

# TODO

# Priorites:
# Refactor helper functions to apply to multiple tables
# Organize different endpoints into different folders using Routers
# Learn to implement refresh tokens

# Later on:
# Implement leaderboard logic
# Migrate to PostgreSQL for easier deployment

# ---------- CONSTANTS ---------- #

load_dotenv()

TOKEN_EXPIRATION_TIME = 30
SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = os.environ["ALGORITHM"]


# ---------- SQLModel SETUP ---------- #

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


# ---------- API CONFIG ---------- #

app = FastAPI(root_path="/api/v1", lifespan=lifespan)

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="test_auth"
)  # Change URL back to auth when done testing

origins = ["*"]  # All origins for now

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def get_current_user(
    session: SessionDep, token: str = Depends(oauth2_scheme)
) -> User | None:

    try:
        # Decode the jwt token and extract the username from the payload
        payload = jwt.decode(token, SECRET_KEY, algorithms=ALGORITHM)
        current_username = payload.get("sub")

        if current_username is None:
            raise HTTPException(status_code=401, detail="Authentication Error.")

    except JWTError:
        raise HTTPException(status_code=401, detail="Authentication Error.")

    matching_user_in_db = session.exec(
        select(User).where(User.username == current_username)
    ).first()

    return matching_user_in_db


# ---------- API ENDPOINTS ---------- #


@app.get("/")
async def root():
    return {"Status": "Nox List API is currently active!"}


@app.get("/levels", response_model=ResponseModel[list[Level]])
async def read_all_levels(session: SessionDep, limit=Query(default=50)):

    try:
        all_levels = get_all_levels(session, limit)
        return {"data": all_levels}

    except:
        raise HTTPException(status_code=404, detail="There are no levels to display")


@app.get("/levels/{level_id}", response_model=ResponseModel[Level])
async def read_level_at_id(session: SessionDep, level_id: int):

    try:

        this_level = get_level_by_id(session, level_id)
        return {"data": this_level}

    except:
        raise HTTPException(
            status_code=404, detail=f"Level with ID {level_id} not found!"
        )


@app.get("/levels/pos/{pos}", response_model=ResponseModel[Level])
async def read_level_at_pos(session: SessionDep, pos: int):

    this_level = get_level_by_pos(session, pos)
    if this_level is None:
        raise HTTPException(
            status_code=404, detail=f"Level at position {pos} not found!"
        )

    return {"data": this_level}


@app.post("/levels", response_model=ResponseModel[Level], status_code=201)
async def create_level(
    level: LevelCreate,
    session: SessionDep,
    current_user: User = Depends(get_current_user),
):

    if current_user.permission_level < 50:
        raise HTTPException(status_code=401)

    try:

        # Find the lowest level on the list
        lowest_level = get_lowest_level(session)

        # Add to the bottom if position is not given
        if level.list_position is None and lowest_level:
            level.list_position = lowest_level.list_position + 1

        new_level_model = Level.model_validate(
            level, update={"list_position": level.list_position}
        )

        # Check if a level already exists at the new position
        level_at_pos = get_level_by_pos(session, new_level_model.list_position)

        if level_at_pos:

            affected_levels = get_affected_levels_post(
                session=session, pos=new_level_model.list_position
            )

            shift_down_levels(
                session=session,
                affected_levels=affected_levels,
            )

        session.add(new_level_model)
        save_changes(session, new_level_model)

        return {"data": new_level_model}

    except ValidationError:
        raise HTTPException(status_code=400, detail="Invalid level data provided.")


@app.patch("/levels/{level_id}", response_model=ResponseModel[Level])
async def update_level_pos(
    session: SessionDep,
    level_id: int,
    current_user: User = Depends(get_current_user),
    new_pos: int = Query(ge=1, le=1000),
):

    this_level = get_level_by_id(session, level_id)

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
        affected_levels = get_affected_levels_reorder(
            session, pos, new_pos, move_levels_up=True
        )
        shift_down_levels(session, affected_levels)

    # Level moved down
    elif new_pos > pos:
        affected_levels = get_affected_levels_reorder(
            session, pos, new_pos, move_levels_up=False
        )
        shift_up_levels(session, affected_levels)

    this_level.list_position = new_pos
    save_changes(session, this_level)

    return {"data": this_level}


@app.delete("/levels/{level_id}")
async def delete_level_at_id(
    session: SessionDep, level_id: int, current_user: User = Depends(get_current_user)
):

    if current_user.permission_level < 50:
        raise HTTPException(status_code=401)

    this_level = get_level_by_id(session, level_id)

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

    shift_up_levels(session, affected_levels)

    session.delete(this_level)
    session.commit()

    return Response(status_code=204)


@app.delete("/levels")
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


@app.get("/auth/discord/login", status_code=307)
async def discord_login():

    state = secrets.token_urlsafe(32)

    params = {
        "client_id": os.environ["DISCORD_CLIENT_ID"],
        "redirect_uri": os.environ["DISCORD_REDIRECT_URI"],
        "state": state,
        "response_type": "code",
        "scope": "identify email guilds",
    }

    url = f"{os.environ['DISCORD_AUTH_URL']}?{urlencode(params)}"

    response = RedirectResponse(url=url)
    response.set_cookie(key="discord_state", value=state, httponly=True, max_age=300)
    return response


@app.get("/auth/discord/callback")
async def discord_callback(
    request: Request, code: str, state: str, response: Response, session: SessionDep
):
    discord_state = request.cookies.get("discord_state")
    if not discord_state or discord_state != state:
        raise HTTPException(status_code=400, detail="Invalid state parameter!")

    token_data = {
        "client_id": os.environ["DISCORD_CLIENT_ID"],
        "client_secret": os.environ["DISCORD_CLIENT_SECRET"],
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": os.environ["DISCORD_REDIRECT_URI"],
    }

    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    async with httpx.AsyncClient() as client:
        token_response = await client.post(
            url=os.environ["DISCORD_TOKEN_URL"], data=token_data, headers=headers
        )

        token_data = token_response.json()
        if "access_token" not in token_data:
            raise HTTPException(
                status_code=400, detail="Failed to obtain access token from Discord!"
            )
        access_token = token_data["access_token"]

        headers = {"Authorization": f"Bearer {access_token}"}
        user_response = await client.get(
            os.environ["DISCORD_USER_URL"], headers=headers
        )
        discord_user = user_response.json()

        servers_response = await client.get(
            "https://discord.com/api/users/@me/guilds", headers=headers
        )
        servers = servers_response.json()

        if not any(server["id"] == os.environ["NOX_SERVER_ID"] for server in servers):
            raise HTTPException(
                status_code=403, detail="You are not in nox motherfucker... RIGHT!?"
            )

        existing_user = session.exec(
            select(User).where(User.discord_id == discord_user["id"])
        ).first()

        if not existing_user:
            new_user = User(
                discord_id=discord_user["id"],
                avatar_hash=discord_user.get("avatar"),
                username=discord_user["username"],
                email=discord_user["email"],
                permission_level=0,
            )
            session.add(new_user)
            session.commit()

    redirect = RedirectResponse(url=os.environ["FRONTEND_URL"])
    redirect.delete_cookie("discord_state")
    redirect.set_cookie(
        key="discord_access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=False,  # Change to True in production with HTTPS
        max_age=token_data.get("expires_in", 604800),
    )
    return redirect


@app.get("/auth/me")
async def get_this_user(request: Request, session: SessionDep):
    access_token = request.cookies.get("discord_access_token")
    if not access_token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    headers = {"Authorization": f"Bearer {access_token}"}
    async with httpx.AsyncClient() as client:
        user_response = await client.get(
            os.environ["DISCORD_USER_URL"], headers=headers
        )

    if user_response.status_code != 200:
        raise HTTPException(status_code=401, detail="Discord token expired or invalid")

    discord_user = user_response.json()

    db_user = session.exec(
        select(User).where(User.discord_id == discord_user["id"])
    ).first()

    return {
        "discord_id": discord_user["id"],
        "username": discord_user["username"],
        "email": discord_user.get("email"),
        "avatar": discord_user.get("avatar"),
        "avatar_hash": discord_user.get("avatar"),
        "user_id": db_user.user_id if db_user else None,
        "permission_level": db_user.permission_level if db_user else 0,
    }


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


# ---------- HELPER FUNCTIONS ---------- #


def hash_password(password: str) -> bytes:
    password_bytes = password.encode("utf-8")
    password_salt = bcrypt.gensalt(12)
    hashed_password = bcrypt.hashpw(password_bytes, password_salt)
    return hashed_password


def verify_password(input_pw: str, stored_pw: str) -> bool:
    stored_pw_bytes = stored_pw.encode("utf-8")
    input_pw_bytes = input_pw.encode("utf-8")
    return bcrypt.checkpw(input_pw_bytes, stored_pw_bytes)


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    exp = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRATION_TIME)
    to_encode.update({"exp": exp})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, ALGORITHM)
    return encoded_jwt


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


# Commit and refresh session
def save_changes(session: SessionDep, level: Level):
    session.commit()
    session.refresh(level)
    return level
