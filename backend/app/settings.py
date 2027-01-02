"""Secrets from environment variables, and settings from study.toml."""

import os
import tomllib
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, ValidationError

SETTINGS_FILE = Path(__file__).parents[1] / "study.toml"
MIN_SECRET_LENGTH = 32
MIN_SIGNUP_CODE_LENGTH = 16
MAX_BATCH = 500


class SetupError(Exception):
    """Something the person deploying the app still needs to set up."""


class StudySettings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    timezone: ZoneInfo = ZoneInfo("UTC")
    batch_size: int = Field(default=20, ge=1, le=MAX_BATCH)
    max_gap_days: int = Field(default=60, ge=1, le=36500)
    max_users: int = Field(default=20, ge=1)


def read_settings(content: str) -> StudySettings:
    try:
        return StudySettings.model_validate(tomllib.loads(content))
    except tomllib.TOMLDecodeError as error:
        raise SetupError(f"study.toml cannot be read: {error}") from None
    except ValidationError as error:
        first = error.errors()[0]
        raise SetupError(f"study.toml: {'.'.join(map(str, first['loc']))}: {first['msg']}") from None


@cache
def study_settings() -> StudySettings:
    return read_settings(SETTINGS_FILE.read_text(encoding="utf-8"))


# The rest are read when needed, so tests can change them.


def database_url(*, direct: bool = False) -> str:
    """The database address. `direct` skips Neon's connection pooler, which migrations need."""
    url = (direct and os.getenv("DATABASE_URL_UNPOOLED")) or os.getenv("DATABASE_URL")
    if not url:
        raise SetupError("DATABASE_URL is not set")
    scheme, separator, rest = url.partition("://")
    if not separator or scheme not in ("postgres", "postgresql"):
        raise SetupError("DATABASE_URL must start with postgresql://")
    return f"postgresql+psycopg://{rest}"


def app_password() -> str:
    password = os.getenv("APP_PASSWORD")
    if not password:
        raise SetupError("APP_PASSWORD is not set")
    return password


def signup_code() -> str | None:
    """What people need to sign up. None if sign-ups are closed."""
    code = os.getenv("SIGNUP_CODE")
    if code and len(code) < MIN_SIGNUP_CODE_LENGTH:
        raise SetupError(f"SIGNUP_CODE must be at least {MIN_SIGNUP_CODE_LENGTH} characters")
    return code or None


def session_secret() -> str:
    secret = os.getenv("SESSION_SECRET", "")
    if len(secret) < MIN_SECRET_LENGTH:
        raise SetupError(f"SESSION_SECRET must be at least {MIN_SECRET_LENGTH} characters")
    return secret


def on_vercel() -> bool:
    return bool(os.getenv("VERCEL"))
