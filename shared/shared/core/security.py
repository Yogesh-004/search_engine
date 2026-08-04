from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from shared.core.config import get_settings
from shared.core.errors import UnauthorizedError

PBKDF2_ITERATIONS = 600_000
_ALGO = "sha256"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(_ALGO, password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return "pbkdf2${}${}${}".format(
        PBKDF2_ITERATIONS,
        base64.b64encode(salt).decode("ascii"),
        base64.b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, stored: str) -> bool:
    try:
        _, iterations, salt_b64, digest_b64 = stored.split("$")
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        computed = hashlib.pbkdf2_hmac(_ALGO, password.encode("utf-8"), salt, int(iterations))
        return hmac.compare_digest(computed, expected)
    except (ValueError, TypeError):
        return False


def _create_token(
    subject: str, token_type: str, ttl: int, extra: dict[str, Any] | None = None
) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    return _create_token(str(user_id), "access", settings.access_token_ttl, extra)


def create_refresh_token(user_id: int, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    return _create_token(str(user_id), "refresh", settings.refresh_token_ttl, extra)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("invalid token") from exc
    if expected_type and payload.get("type") != expected_type:
        raise UnauthorizedError("invalid token type")
    return payload


_bearer = HTTPBearer(auto_error=False)


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> int:
    if credentials is None:
        raise UnauthorizedError("missing bearer token")
    payload = decode_token(credentials.credentials, expected_type="access")
    try:
        return int(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise UnauthorizedError("invalid token subject") from exc


async def extract_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return None
