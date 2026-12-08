"""Booking, fixed ₹100 payment verification, and in-session messaging routes."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from . import repository as repo
from .database import db_session
from .payment import (
    PaymentGatewayError,
    create_payment_order,
    verify_payment_confirmation,
)
from .schemas import (
    BookingUpdateRequest,
    ConfirmPaymentRequest,
    CreateBookingRequest,
    MessageCreateRequest,
)
from .security import get_current_claims

router = APIRouter(prefix="/api/v1/bookings", tags=["Bookings & Payments"])


def _authorize_booking_participant(
    booking: dict[str, Any],
    user_id: int,
) -> None:
    if user_id not in (booking["client_id"], booking["therapist_id"]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this booking.",
        )


@router.post("", status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: CreateBookingRequest,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Create a ₹100 therapy session booking and return payment order details."""
    settings = request.app.state.settings
    client_id = int(claims["sub"])
    client_email = str(claims.get("email", ""))

    if client_id == payload.therapist_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot book a session with yourself.",
        )

    with db_session(settings.db_path) as conn:
        therapist = repo.get_therapist_by_id(conn, payload.therapist_id)
        if not therapist:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected Psychologist/Therapist does not exist.",
            )
        if not therapist["is_available"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This therapist is currently unavailable for new bookings.",
            )
        if payload.session_slot not in therapist["available_slots"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected time slot is not offered by this therapist.",
            )
        if repo.is_slot_booked(
            conn, payload.therapist_id, payload.session_date, payload.session_slot
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This time slot has already been booked. Please choose another slot.",
            )

        receipt_ref = f"mc100_{client_id}_{payload.therapist_id}_{payload.session_date}"
        try:
            payment_order = create_payment_order(settings, receipt_ref, client_email)
        except PaymentGatewayError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc

        booking = repo.create_booking_record(
            conn,
            client_id=client_id,
            therapist_id=payload.therapist_id,
            session_date=payload.session_date,
            session_slot=payload.session_slot,
            concern_note=payload.concern_note,
            payment_provider=payment_order["provider"],
            payment_order_id=payment_order["order_id"],
        )

    return {
        "booking": booking,
        "payment_order": payment_order,
        "checkout_url": f"/pay/{booking['id']}",
    }


@router.post("/{booking_id}/confirm-payment")
def confirm_booking_payment(
    booking_id: int,
    payload: ConfirmPaymentRequest,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Verify the ₹100 payment and confirm the therapy session."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])

    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking["client_id"] != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the booking client can confirm payment.",
            )
        if booking["booking_status"] == "cancelled":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cancelled bookings cannot be paid.",
            )
        if booking["payment_status"] == "paid":
            return {"booking": booking, "message": "Payment already verified."}

        ok, result = verify_payment_confirmation(
            settings=settings,
            booking_provider=booking["payment_provider"],
            expected_order_id=booking["payment_order_id"],
            submitted_order_id=payload.order_id,
            payment_id=payload.payment_id,
            signature=payload.signature,
        )
        if not ok:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=result)

        try:
            confirmed = repo.mark_booking_paid(conn, booking_id, payment_id=result)
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Slot was just booked by another user. Please choose another slot.",
            ) from exc

    return {"booking": confirmed, "message": "₹100 payment confirmed. Session is ready!"}


@router.get("")
def list_my_bookings(
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """List bookings belonging to the authenticated client or therapist."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    role = str(claims.get("role", "client"))
    with db_session(settings.db_path) as conn:
        bookings = repo.list_bookings_for_user(conn, user_id, role)
    return {"count": len(bookings), "bookings": bookings}


@router.get("/{booking_id}")
def get_booking_detail(
    booking_id: int,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Get a single booking detail for either its client or therapist."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        _authorize_booking_participant(booking, user_id)
    return {"booking": booking}


@router.patch("/{booking_id}")
def update_booking_by_therapist(
    booking_id: int,
    payload: BookingUpdateRequest,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Allow the assigned therapist to update meeting link, notes, or status."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        if booking["therapist_id"] != user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned therapist can update this booking.",
            )
        updated = repo.update_booking_details(
            conn,
            booking_id,
            booking_status=payload.booking_status,
            meeting_link=payload.meeting_link,
            therapist_notes=payload.therapist_notes,
        )
    return {"booking": updated}


@router.get("/{booking_id}/messages")
def get_messages(
    booking_id: int,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Retrieve in-session chat history after ₹100 payment confirmation."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        _authorize_booking_participant(booking, user_id)
        if booking["payment_status"] != "paid":
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Please complete the ₹100 payment to unlock session chat.",
            )
        messages = repo.list_session_messages(conn, booking_id)
    return {"booking_id": booking_id, "messages": messages}


@router.post("/{booking_id}/messages", status_code=status.HTTP_201_CREATED)
def post_message(
    booking_id: int,
    payload: MessageCreateRequest,
    request: Request,
    claims: dict[str, Any] = Depends(get_current_claims),
) -> dict[str, Any]:
    """Send an in-session chat message between the booked client and therapist."""
    settings = request.app.state.settings
    user_id = int(claims["sub"])
    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
        _authorize_booking_participant(booking, user_id)
        if booking["payment_status"] != "paid":
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Please complete the ₹100 payment to send session messages.",
            )
        message = repo.create_session_message(
            conn,
            booking_id=booking_id,
            sender_id=user_id,
            content=payload.content,
        )
    return {"message": message}
