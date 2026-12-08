"""Authentication routes: registration, login, and current user profile."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from . import repository as repo
from .database import db_session
from .schemas import LoginRequest, RegisterRequest
from .security import (
    create_access_token,
    get_current_claims,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request) -> dict[str, Any]:
    """Register a new Psychologist/Therapist (with ₹100 session setup) or Client."""
    settings = request.app.state.settings
    pw_hash = hash_password(payload.password)

    with db_session(settings.db_path) as conn:
        if repo.get_user_by_email(conn, payload.email):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )
        try:
            user_row = repo.create_user_account(
                conn,
                email=payload.email,
                full_name=payload.full_name,
                phone=payload.phone,
                role=payload.role,
                password_hash=pw_hash,
                title=payload.title,
                specialization=payload.specialization,
                qualification=payload.qualification,
                experience_years=payload.experience_years,
                languages=payload.languages,
                bio=payload.bio,
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            ) from exc

        user = repo.row_to_user(user_row)
        therapist_profile = (
            repo.get_therapist_by_id(conn, user["id"]) if payload.role == "therapist" else None
        )

    token = create_access_token(
        user_id=user["id"],
        role=user["role"],
        email=user["email"],
        secret_key=settings.secret_key,
        ttl_seconds=settings.token_ttl_seconds,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
        "therapist_profile": therapist_profile,
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request) -> dict[str, Any]:
    """Authenticate an existing Psychologist/Therapist or Client."""
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        user_row = repo.get_user_by_email(conn, payload.email)
        if not user_row or not verify_password(payload.password, user_row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )
        user = repo.row_to_user(user_row)
        therapist_profile = (
            repo.get_therapist_by_id(conn, user["id"]) if user["role"] == "therapist" else None
        )

    token = create_access_token(
        user_id=user["id"],
        role=user["role"],
        email=user["email"],
        secret_key=settings.secret_key,
        ttl_seconds=settings.token_ttl_seconds,
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": user,
        "therapist_profile": therapist_profile,
    }


@router.get("/me")
def get_me(
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Return the authenticated user's details and therapist profile if applicable."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    with db_session(settings.db_path) as conn:
        user_row = repo.get_user_by_id(conn, user_id)
        if not user_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        user = repo.row_to_user(user_row)
        therapist_profile = (
            repo.get_therapist_by_id(conn, user_id) if user["role"] == "therapist" else None
        )
    return {"user": user, "therapist_profile": therapist_profile}
