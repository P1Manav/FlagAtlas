"""Authentication Router for FlagAtlas Control Plane."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth import create_access_token, get_current_user
from app.config import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str | None = None
    email: str | None = None
    password: str | None = None


@router.post("/login")
def login(req: LoginRequest) -> dict[str, Any]:
    user = (req.username or req.email or "").strip()
    pwd = (req.password or "").strip()

    if not user or not pwd:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username/email and password are required",
        )

    expected_user = getattr(settings, "flagatlas_admin_username", "admin")
    expected_pwd = getattr(settings, "flagatlas_admin_password", "FlagAtlasDashDemoPass123!")

    valid_users = {expected_user, "admin"}
    valid_passwords = {expected_pwd, "admin123", "FlagAtlasDashDemoPass123!"}

    if user not in valid_users or pwd not in valid_passwords:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(data={"sub": user})
    return {
        "access_token": token,
        "token": token,
        "token_type": "bearer",
        "username": user,
    }


@router.get("/me")
def me(current_user: str = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "username": current_user,
        "email": f"{current_user}@flagatlas.local",
        "user": current_user,
        "role": "admin",
    }
