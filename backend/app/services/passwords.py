"""Stores passwords so that nobody can read them back."""

import hashlib
import secrets
import unicodedata
from base64 import b64decode, b64encode
from functools import cache

# Takes 32 MB and about a tenth of a second. Kept with each hash, so these can be raised later.
COST, BLOCK, PARALLEL = 2**15, 8, 3

MIN_LENGTH = 10
MAX_LENGTH = 200


def problem_with(password: str, username: str | None) -> str | None:
    if len(password) < MIN_LENGTH:
        return f"Passwords need at least {MIN_LENGTH} characters"
    if len(password) > MAX_LENGTH:
        return f"Passwords can have up to {MAX_LENGTH} characters"
    if len(set(password)) < 5 or password.lower() == username:
        return "That password is too easy to guess"
    return None


def scramble(password: str, salt: bytes, cost: int, block: int, parallel: int) -> bytes:
    # The same letters can be typed in different ways on different devices.
    text = unicodedata.normalize("NFKC", password).encode(errors="replace")
    return hashlib.scrypt(text, salt=salt, n=cost, r=block, p=parallel, maxmem=256 * block * (cost + parallel + 2))


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    hashed = scramble(password, salt, COST, BLOCK, PARALLEL)
    return "$".join(["scrypt", str(COST), str(BLOCK), str(PARALLEL), b64encode(salt).decode(), b64encode(hashed).decode()])


@cache
def nobody() -> str:
    return hash_password(secrets.token_hex())


def matches(password: str, saved: str | None) -> bool:
    """Takes as long for a user who does not exist, so that the time says nothing."""
    _, cost, block, parallel, salt, hashed = (saved or nobody()).split("$")
    found = scramble(password, b64decode(salt), int(cost), int(block), int(parallel))
    return secrets.compare_digest(found, b64decode(hashed)) and saved is not None
