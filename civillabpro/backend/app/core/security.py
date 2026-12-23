"""Password hashing and token handling.

Access tokens are short-lived JWTs. Refresh tokens are opaque random strings,
stored only as SHA-256 digests, rotated on every use and revocable.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings
from app.core.database import utcnow

_hasher = PasswordHasher()  # Argon2id with the library's current defaults


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, org_id: uuid.UUID, role: str) -> tuple[str, int]:
    s = get_settings()
    now = utcnow()
    ttl = s.access_token_minutes * 60
    payload = {"sub": str(user_id), "org": str(org_id), "role": role, "iat": now, "exp": now + timedelta(seconds=ttl), "typ": "access"}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), ttl


def decode_access_token(token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError when the token is invalid or expired."""
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm], options={"require": ["exp", "sub", "org"]})
    if payload.get("typ") != "access":
        raise jwt.InvalidTokenError("not an access token")
    return payload


CHALLENGE_S = 300  # five minutes to enter the code after the password (IDN-015)


def create_challenge(user_id: uuid.UUID, password_hash: str) -> tuple[str, int]:
    """The token that carries a sign-in from the password to the second factor: the user, a fingerprint of the password hash (a
    password changed in between ends it), five minutes. It is not an access token and is refused as one."""
    s = get_settings()
    now = utcnow()
    payload = {"sub": str(user_id), "pwd": digest(password_hash)[:16], "iat": now, "exp": now + timedelta(seconds=CHALLENGE_S), "typ": "2fa"}
    return jwt.encode(payload, s.jwt_secret, algorithm=s.jwt_algorithm), CHALLENGE_S


def decode_challenge(token: str) -> dict[str, Any]:
    """Raises jwt.PyJWTError when the token is invalid, expired, or not a sign-in challenge."""
    s = get_settings()
    payload = jwt.decode(token, s.jwt_secret, algorithms=[s.jwt_algorithm], options={"require": ["exp", "sub", "pwd"]})
    if payload.get("typ") != "2fa":
        raise jwt.InvalidTokenError("not a sign-in challenge")
    return payload


def new_refresh_token() -> tuple[str, str, datetime]:
    """Return (token for the client, digest for the database, expiry)."""
    token = secrets.token_urlsafe(48)
    return token, digest(token), utcnow() + timedelta(days=get_settings().refresh_token_days)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
