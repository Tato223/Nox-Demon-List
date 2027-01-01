import bcrypt
from dotenv import load_dotenv
import os
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from datetime import datetime, timezone, timedelta
from backend.modules.tables import User
from sqlmodel import select
from fastapi import Depends, HTTPException
from backend.services.db_service import SessionDep
from ..services import auth_service

load_dotenv()

TOKEN_EXPIRATION_TIME = 30
SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = os.environ["ALGORITHM"]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="test_auth")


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


async def get_current_user(
    session: SessionDep, token: str = Depends(oauth2_scheme)
) -> User | None:

    try:
        # Decode the jwt token and extract the username from the payload
        payload = jwt.decode(
            token, auth_service.SECRET_KEY, algorithms=auth_service.ALGORITHM
        )
        current_username = payload.get("sub")

        if current_username is None:
            raise HTTPException(status_code=401, detail="Authentication Error.")

    except JWTError:
        raise HTTPException(status_code=401, detail="Authentication Error.")

    matching_user_in_db = session.exec(
        select(User).where(User.username == current_username)
    ).first()

    return matching_user_in_db


def get_current_user_permission_level(
    current_user: User = Depends(get_current_user),
) -> int:
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication Error.")
    return current_user.permission_level
