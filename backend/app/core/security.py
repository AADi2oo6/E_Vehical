"""Argon2 password hashing, JWT authentication, and RBAC dependencies."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.user import User, UserRole

_hasher = PasswordHasher()
_bearer = HTTPBearer(auto_error=False)


def hash_password(plain_password: str) -> str:
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return _hasher.verify(hashed_password, plain_password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def _require_jwt_secret(settings: Settings) -> str:
    if not settings.jwt_secret_key or settings.jwt_secret_key.startswith("REPLACE_"):
        raise AppError(
            code="JWT_SECRET_NOT_CONFIGURED",
            message="JWT_SECRET_KEY is not configured in the backend environment.",
            status_code=500,
        )
    return settings.jwt_secret_key


def create_access_token(user: User, settings: Settings) -> str:
    secret = _require_jwt_secret(settings)
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    payload: dict[str, Any] = {
        "sub": str(user.id),
        "email": user.email,
        "role": user.role.value,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> dict[str, Any]:
    secret = _require_jwt_secret(settings)
    try:
        return jwt.decode(token, secret, algorithms=[settings.jwt_algorithm])
    except jwt.ExpiredSignatureError as exc:
        raise AppError("TOKEN_EXPIRED", "Access token has expired.", 401) from exc
    except jwt.InvalidTokenError as exc:
        raise AppError("INVALID_TOKEN", "Invalid authentication token.", 401) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or not credentials.credentials:
        raise AppError("AUTH_REQUIRED", "Authentication token required.", 401)
    payload = decode_access_token(credentials.credentials, settings)
    sub = payload.get("sub")
    if not sub:
        raise AppError("INVALID_TOKEN", "Token subject missing.", 401)
    try:
        user_id = uuid.UUID(str(sub))
    except ValueError as exc:
        raise AppError("INVALID_TOKEN", "Invalid user identifier in token.", 401) from exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise AppError("USER_NOT_FOUND", "User account not found or inactive.", 401)
    return user


def require_roles(*allowed_roles: UserRole):
    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise AppError(
                code="FORBIDDEN",
                message=f"Role '{user.role.value}' lacks permission for this action.",
                status_code=403,
            )
        return user

    return _dependency
