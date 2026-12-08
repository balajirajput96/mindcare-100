"""Therapist directory, profile management, and therapist dashboard routes."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from . import repository as repo
from .config import FIXED_SESSION_PRICE_INR
from .database import db_session
from .schemas import TherapistProfileUpdate
from .security import get_current_claims

router = APIRouter(prefix="/api/v1/therapists", tags=["Therapists"])


def _require_therapist(claims: dict[str, Any]) -> int:
    if claims.get("role") != "therapist":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Psychologist/Therapist accounts can perform this action.",
        )
    return int(claims["sub"])


@router.get("")
def get_therapists(
    request: Request,
    q: str = Query(default="", max_length=100),
    language: str = Query(default="", max_length=50),
    include_unavailable: bool = Query(default=False),
) -> dict[str, Any]:
    """List online Psychologists & Therapists with fixed ₹100 session fee."""
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        therapists = repo.list_therapists(
            conn,
            query=q,
            language=language,
            available_only=not include_unavailable,
        )
    return {
        "session_price_inr": FIXED_SESSION_PRICE_INR,
        "count": len(therapists),
        "therapists": therapists,
    }


@router.get("/me/dashboard")
def get_therapist_dashboard(
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Return the logged-in therapist's profile, bookings, and ₹100 earnings summary."""
    therapist_id = _require_therapist(claims)
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        profile = repo.get_therapist_by_id(conn, therapist_id)
        if not profile:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")
        bookings = repo.list_bookings_for_user(conn, therapist_id, "therapist")

    paid_bookings = [b for b in bookings if b["payment_status"] == "paid"]
    completed_sessions = [b for b in paid_bookings if b["booking_status"] == "completed"]
    return {
        "profile": profile,
        "stats": {
            "session_price_inr": FIXED_SESSION_PRICE_INR,
            "total_paid_sessions": len(paid_bookings),
            "completed_sessions": len(completed_sessions),
            "upcoming_sessions": sum(1 for b in paid_bookings if b["booking_status"] == "confirmed"),
            "total_earnings_inr": len(paid_bookings) * FIXED_SESSION_PRICE_INR,
        },
        "bookings": bookings,
    }


@router.put("/me/profile")
def update_my_profile(
    payload: TherapistProfileUpdate,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Update the logged-in therapist's profile and availability slots (price stays ₹100)."""
    therapist_id = _require_therapist(claims)
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        updated = repo.update_therapist_profile(
            conn,
            therapist_id,
            payload.model_dump(exclude_unset=True),
        )
        if not updated:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found.")
    return {"profile": updated}


@router.get("/{therapist_id}")
def get_therapist_detail(therapist_id: int, request: Request) -> dict[str, Any]:
    """Fetch public details and time slots for a specific therapist."""
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        therapist = repo.get_therapist_by_id(conn, therapist_id)
        if not therapist:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Therapist not found.",
            )
    return {"therapist": therapist}
