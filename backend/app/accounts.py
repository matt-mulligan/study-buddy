"""Routes for logging in and looking after accounts."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import Field
from sqlalchemy import select

from app.database import Database
from app.models import User
from app.schemas import Schema
from app.services import auth
from app.settings import SetupError, signup_code, study_settings

router = APIRouter(prefix="/api")

# These can be used without a login.
OPEN_PATHS = {"/api/access", "/api/login", "/api/logout", "/api/setup", "/api/signup", "/api/reset"}

Secret = Annotated[str, Field(max_length=1000)]


class Access(Schema):
    """Which ways in to offer."""

    needs_setup: bool
    sign_up_open: bool


class Login(Schema):
    username: Secret
    password: Secret


class Setup(Login):
    site_password: Secret


class SignUp(Login):
    code: Secret


class Reset(Schema):
    token: Secret
    password: Secret


class PasswordChange(Schema):
    current: Secret
    password: Secret


class Confirmation(Schema):
    password: Secret


class AccountDetails(Schema):
    id: UUID
    username: str
    is_owner: bool


class Person(Schema):
    id: UUID
    username: str | None
    is_owner: bool
    created_at: datetime


class People(Schema):
    people: list[Person]
    max_users: int
    # Empty if sign-ups are closed.
    sign_up_code: str | None


class ResetToken(Schema):
    token: str


def open_code() -> str | None:
    try:
        return signup_code()
    except SetupError:
        return None


@router.get("/access")
def access(db: Database) -> Access:
    owner_name = db.scalars(select(User.username).where(User.is_owner)).one()
    return Access(needs_setup=owner_name is None, sign_up_open=open_code() is not None)


@router.post("/login", status_code=204)
def log_in(login: Login, request: Request, response: Response, db: Database) -> None:
    auth.remember(response, auth.log_in(db, auth.client_address(request), login.username, login.password))


@router.post("/logout", status_code=204)
def log_out(response: Response) -> None:
    auth.forget(response)


@router.post("/setup", status_code=204)
def set_up(setup: Setup, request: Request, response: Response, db: Database) -> None:
    address = auth.client_address(request)
    auth.remember(response, auth.set_up_owner(db, address, setup.site_password, setup.username, setup.password))


@router.post("/signup", status_code=204)
def sign_up(new: SignUp, request: Request, response: Response, db: Database) -> None:
    address = auth.client_address(request)
    auth.remember(response, auth.sign_up(db, address, new.code, new.username, new.password))


@router.post("/reset", status_code=204)
def reset_password(reset: Reset, response: Response, db: Database) -> None:
    auth.remember(response, auth.use_reset(db, reset.token, reset.password))


@router.get("/account")
def account(account: auth.CurrentAccount) -> AccountDetails:
    return AccountDetails(id=account.id, username=account.username, is_owner=account.is_owner)


@router.post("/account/password", status_code=204)
def change_password(
    change: PasswordChange, account: auth.CurrentAccount, request: Request, response: Response, db: Database
) -> None:
    address = auth.client_address(request)
    auth.remember(response, auth.change_password(db, address, account, change.current, change.password))


@router.post("/account/log-out-others", status_code=204)
def log_out_others(account: auth.CurrentAccount, response: Response, db: Database) -> None:
    auth.remember(response, auth.log_out_others(db, account))


@router.post("/account/delete", status_code=204)
def delete_account(
    confirmation: Confirmation, account: auth.CurrentAccount, request: Request, response: Response, db: Database
) -> None:
    auth.delete_own(db, auth.client_address(request), account, confirmation.password)
    auth.forget(response)


@router.get("/people")
def list_people(owner: auth.Owner, db: Database) -> People:
    users = db.scalars(select(User).order_by(User.is_owner.desc(), User.created_at))
    return People(
        people=[Person(id=u.id, username=u.username, is_owner=u.is_owner, created_at=u.created_at) for u in users],
        max_users=study_settings().max_users,
        sign_up_code=open_code(),
    )


@router.post("/people/{person_id}/reset")
def make_reset_link(person_id: UUID, owner: auth.Owner, db: Database) -> ResetToken:
    return ResetToken(token=auth.make_reset(db, person_id))


@router.delete("/people/{person_id}", status_code=204)
def remove_person(person_id: UUID, owner: auth.Owner, db: Database) -> None:
    auth.remove(db, person_id)
