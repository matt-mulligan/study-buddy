"""One password, and a signed cookie that remembers the device."""

import hashlib
import secrets
from datetime import timedelta
from ipaddress import IPv6Address, ip_address, ip_network
from uuid import UUID

from fastapi import Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import LoginAttempt, User
from app.settings import SetupError, app_password, on_vercel, session_secret

COOKIE = "study_buddy_session"
COOKIE_LIFETIME = timedelta(days=90)

MAX_WRONG = 5
WRONG_WINDOW = timedelta(minutes=15)
KEEP_WRONG_FOR = timedelta(days=1)


class WrongPassword(Exception):
    pass


class TooManyAttempts(Exception):
    pass


def signer() -> URLSafeTimedSerializer:
    # The password is part of the key, so changing it logs every device out.
    password = hashlib.sha256(app_password().encode()).hexdigest()
    return URLSafeTimedSerializer([f"{session_secret()}:{password}"], salt="session")


def client_address(request: Request) -> str:
    address = request.client.host if request.client else "unknown"
    # Vercel sets this header itself. Elsewhere a visitor could make it up.
    if on_vercel():
        address = request.headers.get("x-real-ip", address)
    try:
        ip = ip_address(address)
    except ValueError:
        return address
    # One IPv6 connection usually has a whole /64 of addresses to choose from.
    return str(ip_network(f"{ip}/64", strict=False)) if isinstance(ip, IPv6Address) else str(ip)


def log_in(db: Session, password: str, address: str) -> UUID:
    """Check the password and return the user's id."""
    expected = app_password()
    session_secret()  # Report a missing secret before anything else.
    # One attempt at a time per address, so that a burst cannot get past the limit.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(address, 0))))
    recent = db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.address == address, LoginAttempt.created_at > func.now() - WRONG_WINDOW)
    )
    if recent >= MAX_WRONG:
        raise TooManyAttempts
    if not secrets.compare_digest(password.encode(), expected.encode()):
        db.add(LoginAttempt(address=address))
        db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < func.now() - KEEP_WRONG_FOR))
        db.commit()
        raise WrongPassword
    db.execute(delete(LoginAttempt).where(LoginAttempt.address == address))
    user_id = db.scalars(select(User.id).order_by(User.created_at).limit(1)).one()
    db.commit()
    return user_id


def remember(response: Response, user_id: UUID) -> None:
    response.set_cookie(
        COOKIE,
        signer().dumps(str(user_id)),
        max_age=int(COOKIE_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=on_vercel(),
    )


def forget(response: Response) -> None:
    response.delete_cookie(COOKIE, httponly=True, samesite="lax", secure=on_vercel())


def current_user(request: Request) -> UUID | None:
    """Who is logged in on this device, if anyone."""
    cookie = request.cookies.get(COOKIE)
    if not cookie:
        return None
    try:
        return UUID(signer().loads(cookie, max_age=int(COOKIE_LIFETIME.total_seconds())))
    except (BadSignature, SetupError, ValueError):
        return None
