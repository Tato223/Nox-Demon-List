import bcrypt
from dotenv import load_dotenv
import os
from jose import jwt, JWTError
from datetime import datetime, timezone, timedelta

load_dotenv()

TOKEN_EXPIRATION_TIME = 30
SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = os.environ["ALGORITHM"]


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
