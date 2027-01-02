"""Accounts, and a signed cookie that remembers the device."""

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import timedelta
from ipaddress import IPv6Address, ip_address, ip_network
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database import engine
from app.models import LoginAttempt, User
from app.services import library, passwords
from app.settings import SetupError, app_password, on_vercel, session_secret, signup_code, study_settings

COOKIE = "study_buddy_session"
COOKIE_LIFETIME = timedelta(days=90)
RESET_LIFETIME = timedelta(days=3)

MAX_WRONG = 5
WRONG_WINDOW = timedelta(minutes=15)
KEEP_WRONG_FOR = timedelta(days=1)

USERNAME = re.compile(r"[a-z0-9][a-z0-9_-]{2,29}")


class Refused(Exception):
    """Something the person asked for cannot be done. The message is shown to them."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Account:
    """Who is making this request."""

    id: UUID
    username: str
    is_owner: bool


# The cookie


def signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(session_secret(), salt="account")


def remember(response: Response, user: User) -> None:
    response.set_cookie(
        COOKIE,
        signer().dumps([str(user.id), user.session_version]),
        max_age=int(COOKIE_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=on_vercel(),
    )


def forget(response: Response) -> None:
    response.delete_cookie(COOKIE, httponly=True, samesite="lax", secure=on_vercel())


def find_account(request: Request) -> Account | None:
    """Who is logged in on this device, if anyone."""
    cookie = request.cookies.get(COOKIE)
    if not cookie:
        return None
    try:
        user_id, version = signer().loads(cookie, max_age=int(COOKIE_LIFETIME.total_seconds()))
        with Session(engine()) as db:
            user = db.get(User, UUID(user_id))
            if user is None or user.username is None or user.session_version != version:
                return None
            return Account(user.id, user.username, user.is_owner)
    except (BadSignature, SetupError, ValueError):
        return None


def current_account(request: Request) -> Account:
    return request.state.account


def current_user_id(request: Request) -> UUID:
    return request.state.account.id


def owner_only(request: Request) -> Account:
    if not request.state.account.is_owner:
        raise Refused(403, "Only the owner of this site can do that")
    return request.state.account


CurrentAccount = Annotated[Account, Depends(current_account)]
CurrentUser = Annotated[UUID, Depends(current_user_id)]
Owner = Annotated[Account, Depends(owner_only)]


# Limits on guessing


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


def check_limit(db: Session, address: str) -> None:
    # One attempt at a time per address, so that a burst cannot get past the limit.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended(address, 0))))
    # A right answer does not clear these, or someone with an account could guess for ever.
    recent = db.scalar(
        select(func.count())
        .select_from(LoginAttempt)
        .where(LoginAttempt.address == address, LoginAttempt.created_at > func.now() - WRONG_WINDOW)
    )
    if recent >= MAX_WRONG:
        raise Refused(429, "Too many wrong tries. Try again in 15 minutes")


def wrong(db: Session, address: str, message: str) -> Refused:
    db.add(LoginAttempt(address=address))
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < func.now() - KEEP_WRONG_FOR))
    db.commit()
    return Refused(403, message)


def same_secret(given: str, expected: str) -> bool:
    return secrets.compare_digest(given.encode(errors="replace"), expected.encode())


# Accounts. Each of these gives back a user to log in.


def set_password(user: User, password: str) -> None:
    """Also logs out every device, and stops any link for choosing a new password."""
    if problem := passwords.problem_with(password, user.username):
        raise Refused(400, problem)
    user.password_hash = passwords.hash_password(password)
    user.session_version = (user.session_version or 0) + 1
    user.reset_hash = user.reset_expires = None


def set_username(db: Session, user: User, username: str) -> None:
    username = username.strip().lower()
    if not USERNAME.fullmatch(username):
        raise Refused(400, "Usernames need 3 to 30 letters, numbers, hyphens or underscores")
    # One at a time, so that two people cannot take the same name or the last place.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtextextended("usernames", 0))))
    taken = db.scalar(select(User.id).where(User.username == username))
    if taken and taken != user.id:
        raise Refused(409, "That username is taken")
    user.username = username


def log_in(db: Session, address: str, username: str, password: str) -> User:
    session_secret()  # Report a missing secret before anything else.
    check_limit(db, address)
    username = username.strip().lower()
    user = db.scalar(select(User).where(User.username == username)) if USERNAME.fullmatch(username) else None
    if not passwords.matches(password, user.password_hash if user else None):
        raise wrong(db, address, "That username or password is not right")
    db.commit()
    return user


def set_up_owner(db: Session, address: str, site_password: str, username: str, password: str) -> User:
    """The first time, and whenever the owner has forgotten their login."""
    expected = app_password()
    session_secret()
    check_limit(db, address)
    if not same_secret(site_password, expected):
        raise wrong(db, address, "That site password is not right")
    user = db.scalars(select(User).where(User.is_owner)).one()
    set_username(db, user, username)
    set_password(user, password)
    db.commit()
    return user


def sign_up(db: Session, address: str, code: str, username: str, password: str) -> User:
    expected = signup_code()
    session_secret()
    if expected is None:
        raise Refused(403, "Sign-ups are closed")
    check_limit(db, address)
    if not same_secret(code.strip(), expected):
        raise wrong(db, address, "That sign-up code is not right")
    user = User()
    with db.no_autoflush:
        set_username(db, user, username)
        if db.scalar(select(func.count()).select_from(User)) >= study_settings().max_users:
            raise Refused(403, "This site has no room for more people")
        set_password(user, password)
    db.add(user)
    db.commit()
    return user


def change_password(db: Session, address: str, account: Account, current: str, password: str) -> User:
    user = confirm(db, address, account, current)
    set_password(user, password)
    db.commit()
    return user


def log_out_others(db: Session, account: Account) -> User:
    user = db.get_one(User, account.id)
    user.session_version += 1
    db.commit()
    return user


def confirm(db: Session, address: str, account: Account, password: str) -> User:
    """Makes sure that it is really them, and not someone who found their phone unlocked."""
    check_limit(db, address)
    user = db.get_one(User, account.id)
    if not passwords.matches(password, user.password_hash):
        raise wrong(db, address, "Your current password is not right")
    return user


def delete_own(db: Session, address: str, account: Account, password: str) -> None:
    if account.is_owner:
        raise Refused(403, "The owner's account cannot be deleted")
    confirm(db, address, account, password)
    remove(db, account.id)


# For the owner


def other_user(db: Session, user_id: UUID) -> User:
    user = db.scalar(select(User).where(User.id == user_id, ~User.is_owner))
    if user is None:
        raise Refused(404, "There is no such person")
    return user


def remove(db: Session, user_id: UUID) -> None:
    library.lock(db, user_id)
    other_user(db, user_id)
    db.execute(delete(User).where(User.id == user_id))
    db.commit()


def make_reset(db: Session, user_id: UUID) -> str:
    """A token for a one-time link. Their password keeps working until it is used."""
    token = secrets.token_urlsafe(32)
    user = other_user(db, user_id)
    user.reset_hash = token_hash(token)
    user.reset_expires = func.now() + RESET_LIFETIME
    db.commit()
    return token


def use_reset(db: Session, token: str, password: str) -> User:
    session_secret()
    query = select(User).where(User.reset_hash == token_hash(token), User.reset_expires > func.now())
    user = db.scalar(query.with_for_update())
    if user is None:
        raise Refused(403, "This link has expired or been used already. Ask for a new one")
    set_password(user, password)
    db.commit()
    return user


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode(errors="replace")).hexdigest()
