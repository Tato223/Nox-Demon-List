from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
import os
import secrets
from urllib.parse import urlencode
import httpx
from ..services import auth_service
from ..services.db_service import SessionDep
from ..modules.response_models import ResponseModel, UserResponse
from ..modules.tables import User
from ..services import db_service
from sqlmodel import select

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/discord/login", status_code=307)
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


@router.post("/discord/logout")
async def discord_logout(response: Response):

    response = RedirectResponse(url=os.environ["FRONTEND_URL"])
    response.delete_cookie(
        key="discord_access_token", httponly=True, samesite="lax", secure=False
    )
    return response


@router.get("/discord/callback")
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


@router.get("/me")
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
