"""Web portal, payment checkout page, and Play Store privacy policy routes."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from . import repository as repo
from .config import FIXED_SESSION_PRICE_INR
from .database import db_session

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter(tags=["Web Portal"])


@router.get("/", response_class=HTMLResponse)
def web_home(request: Request) -> HTMLResponse:
    """Serve the online MindCare ₹100 web application."""
    settings = request.app.state.settings
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "session_price_inr": FIXED_SESSION_PRICE_INR,
            "payment_mode": "razorpay" if settings.is_razorpay_enabled else "demo",
        },
    )


@router.get("/pay/{booking_id}", response_class=HTMLResponse)
def web_payment_page(booking_id: int, request: Request) -> HTMLResponse:
    """Serve the dedicated ₹100 checkout page for a booking."""
    settings = request.app.state.settings
    with db_session(settings.db_path) as conn:
        booking = repo.get_booking_by_id(conn, booking_id)
    if not booking:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found.")
    return templates.TemplateResponse(
        request=request,
        name="pay.html",
        context={
            "app_name": settings.app_name,
            "booking": booking,
            "session_price_inr": FIXED_SESSION_PRICE_INR,
            "is_razorpay": settings.is_razorpay_enabled,
            "razorpay_key_id": settings.razorpay_key_id,
        },
    )


@router.get("/privacy-policy", response_class=HTMLResponse)
def privacy_policy(request: Request) -> HTMLResponse:
    """Serve the Privacy Policy page required for Google Play Console submission."""
    settings = request.app.state.settings
    return templates.TemplateResponse(
        request=request,
        name="privacy.html",
        context={
            "app_name": settings.app_name,
            "session_price_inr": FIXED_SESSION_PRICE_INR,
        },
    )
