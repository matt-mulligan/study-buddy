"""Settings and secrets from environment variables. Read when needed, so tests can change them."""

import os

MIN_SECRET_LENGTH = 32


class SetupError(Exception):
    """Something the person deploying the app still needs to set up."""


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


def session_secret() -> str:
    secret = os.getenv("SESSION_SECRET", "")
    if len(secret) < MIN_SECRET_LENGTH:
        raise SetupError(f"SESSION_SECRET must be at least {MIN_SECRET_LENGTH} characters")
    return secret


def on_vercel() -> bool:
    return bool(os.getenv("VERCEL"))
