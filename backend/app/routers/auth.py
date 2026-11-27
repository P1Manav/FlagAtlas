"""Authentication Router for FlagAtlas Control Plane with Rate Limiting and Cookie Support."""

from __future__ import annotations

import time
from typing import Any

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel

from app.auth import create_access_token, get_current_user
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])

# In-memory IP rate limiter: IP -> list of attempt timestamps
_login_attempts: dict[str, list[float]] = {}
RATE_LIMIT_WINDOW = 60.0  # 1 minute
MAX_ATTEMPTS_PER_WINDOW = 5


def check_login_rate_limit(client_ip: str) -> None:
    now = time.time()
    cutoff = now - RATE_LIMIT_WINDOW
    attempts = [t for t in _login_attempts.get(client_ip, []) if t > cutoff]
    if len(attempts) >= MAX_ATTEMPTS_PER_WINDOW:
        _login_attempts[client_ip] = attempts
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please wait 1 minute before trying again.",
        )
    attempts.append(now)
    _login_attempts[client_ip] = attempts


def reset_rate_limits() -> None:
    """Helper for test suites to reset rate limits."""
    _login_attempts.clear()


class LoginRequest(BaseModel):
    username: str | None = None
    email: str | None = None
    password: str | None = None


@router.post("/login")
def login(req: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    client_ip = request.client.host if request.client else "127.0.0.1"
    check_login_rate_limit(client_ip)

    user = (req.username or req.email or "").strip()
    pwd = (req.password or "").strip()

    if not user or not pwd:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username/email and password are required",
        )

    expected_user = getattr(settings, "flagatlas_admin_username", "admin").strip()
    admin_hash = getattr(settings, "flagatlas_admin_password_hash", "").strip()

    # Reject any user that does not match the configured admin username exactly
    if user != expected_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Constant-time bcrypt password comparison
    pwd_valid = False
    if admin_hash:
        try:
            pwd_valid = bcrypt.checkpw(pwd.encode("utf-8"), admin_hash.encode("utf-8"))
        except Exception:
            pwd_valid = False

    if not pwd_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Login succeeded: clear rate limiter for this IP
    _login_attempts.pop(client_ip, None)

    token = create_access_token(data={"sub": user})

    # Set HttpOnly, SameSite=Lax cookie
    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        samesite="lax",
        secure=bool(settings.flagatlas_cookie_secure),
        path="/",
        max_age=86400,
    )

    return {
        "access_token": token,
        "token": token,
        "token_type": "bearer",
        "username": user,
    }


@router.post("/logout")
def logout(response: Response) -> dict[str, str]:
    response.delete_cookie(key="access_token", path="/")
    return {"message": "Logged out successfully"}


@router.get("/me")
def me(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "username": current_user,
        "email": f"{current_user}@flagatlas.local",
        "user": current_user,
        "role": "admin",
    }
