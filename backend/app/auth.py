"""Authentication and JWT Token Management for FlagAtlas Control Plane."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import settings

security_bearer = HTTPBearer(auto_error=False)


def create_access_token(data: dict[str, Any], expires_delta: timedelta | None = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(hours=24))
    to_encode.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(to_encode, settings.flagatlas_jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        return jwt.decode(token, settings.flagatlas_jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
) -> str:
    """Dependency for authenticated endpoints; accepts Bearer token or HttpOnly cookie."""
    token: str | None = None
    if bearer and bearer.credentials:
        token = bearer.credentials.strip()
    elif "access_token" in request.cookies:
        token = request.cookies.get("access_token", "").strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # CSRF defence: Cookie-authenticated state mutations (POST/PUT/DELETE/PATCH) must supply a custom CSRF header
    if request.method in ("POST", "PUT", "DELETE", "PATCH") and not (bearer and bearer.credentials):
        csrf_header = request.headers.get("X-FlagAtlas-CSRF") or request.headers.get("X-Requested-With")
        if not csrf_header:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed: cookie-authenticated mutating requests require 'X-FlagAtlas-CSRF' or 'X-Requested-With' header",
            )

    payload = decode_access_token(token)
    username = payload.get("sub") or payload.get("username")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing user identity",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return str(username)


def get_optional_current_user(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(security_bearer),
) -> str | None:
    """Dependency for endpoints with public vs authenticated tier responses."""
    try:
        return get_current_user(request, bearer)
    except HTTPException:
        return None
