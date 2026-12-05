from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, decode_access_token, verify_password
from app.db.models import Business, CallSession, User
from app.db.session import get_db
from app.services.ws_hub import ws_hub

router = APIRouter(prefix="/auth", tags=["auth"])
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    claims = decode_access_token(creds.credentials)
    user = (
        await db.execute(select(User).where(User.id == claims["sub"], User.is_active.is_(True)))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive user")
    return user


class LoginBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    email: EmailStr
    password: str


class WsTicketBody(BaseModel):
    business_slug: str = "harborview-dental"
    channel: str = "VOICE_WS"


@router.post("/login")
async def login(body: LoginBody, db: Annotated[AsyncSession, Depends(get_db)]) -> dict:
    user = (
        await db.execute(select(User).where(User.email == body.email.lower()))
    ).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    token = create_access_token(
        user_id=user.id,
        business_id=user.business_id,
        email=user.email,
        role=user.role,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "business_id": user.business_id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }


@router.get("/me")
async def me(user: Annotated[User, Depends(get_current_user)]) -> dict:
    return {
        "id": user.id,
        "business_id": user.business_id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
    }


@router.post("/ws-ticket")
async def create_ws_ticket(
    body: WsTicketBody,
    db: Annotated[AsyncSession, Depends(get_db)],
    existing_session_id: Annotated[str | None, Query()] = None,
) -> dict:
    biz = (
        await db.execute(select(Business).where(Business.slug == body.business_slug))
    ).scalar_one_or_none()
    if biz is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business not found")

    if existing_session_id:
        sess = (
            await db.execute(select(CallSession).where(CallSession.id == existing_session_id))
        ).scalar_one_or_none()
        if sess is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    else:
        sess = CallSession(business_id=biz.id, channel=body.channel, status="ACTIVE")
        db.add(sess)
        await db.commit()
        await db.refresh(sess)

    ticket = ws_hub.issue_ticket(sess.id, body.channel)
    return {
        "ticket": ticket,
        "session_id": sess.id,
        "business_name": biz.name,
        "greeting_text": biz.greeting_text,
        "expires_in_seconds": 60,
        "ws_url": f"/ws/voice/{sess.id}?ticket={ticket}",
    }
