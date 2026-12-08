"""Pydantic v2 request and response schemas."""

from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class RegisterRequest(BaseModel):
    """Account registration payload for either a therapist/psychologist or a client."""

    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=80)
    phone: str = Field(default="", max_length=20)
    role: Literal["therapist", "client"]
    # Optional fields used immediately if role == "therapist"
    title: str = Field(default="Psychologist & Therapist", max_length=80)
    specialization: str = Field(
        default="Anxiety, Stress, Depression & Counseling", max_length=200
    )
    qualification: str = Field(default="Certified Psychologist", max_length=120)
    experience_years: int = Field(default=1, ge=0, le=60)
    languages: str = Field(default="Hindi, English", max_length=100)
    bio: str = Field(default="", max_length=1000)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not EMAIL_RE.match(cleaned):
            raise ValueError("Please enter a valid email address.")
        return cleaned

    @field_validator("full_name", "title", "specialization", "qualification", "languages", "bio", "phone")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class LoginRequest(BaseModel):
    """User login credentials."""

    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TherapistProfileUpdate(BaseModel):
    """Therapist profile and slot update payload. Session price remains fixed at ₹100."""

    full_name: str | None = Field(default=None, min_length=2, max_length=80)
    title: str | None = Field(default=None, min_length=2, max_length=80)
    specialization: str | None = Field(default=None, min_length=2, max_length=200)
    qualification: str | None = Field(default=None, min_length=2, max_length=120)
    experience_years: int | None = Field(default=None, ge=0, le=60)
    languages: str | None = Field(default=None, min_length=2, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    available_slots: list[str] | None = Field(default=None, min_length=1, max_length=20)
    meeting_mode: str | None = Field(default=None, min_length=2, max_length=80)
    is_available: bool | None = None

    @field_validator("available_slots")
    @classmethod
    def clean_slots(cls, slots: list[str] | None) -> list[str] | None:
        if slots is None:
            return None
        cleaned = [s.strip() for s in slots if s.strip()]
        if not cleaned:
            raise ValueError("At least one valid time slot is required.")
        return cleaned


class CreateBookingRequest(BaseModel):
    """Client request to book a ₹100 therapy session."""

    therapist_id: int = Field(..., ge=1)
    session_date: str = Field(..., description="YYYY-MM-DD format")
    session_slot: str = Field(..., min_length=2, max_length=40)
    concern_note: str = Field(default="", max_length=600)

    @field_validator("session_date")
    @classmethod
    def validate_date(cls, value: str) -> str:
        cleaned = value.strip()
        try:
            parsed = dt.date.fromisoformat(cleaned)
        except ValueError as exc:
            raise ValueError("session_date must be in YYYY-MM-DD format.") from exc
        if parsed < dt.date.today() - dt.timedelta(days=1):
            raise ValueError("session_date cannot be in the past.")
        return cleaned

    @field_validator("session_slot", "concern_note")
    @classmethod
    def clean_str(cls, value: str) -> str:
        return value.strip()


class ConfirmPaymentRequest(BaseModel):
    """Payment verification payload for either Razorpay or Demo ₹100 checkout."""

    payment_id: str = Field(default="", max_length=120)
    order_id: str = Field(default="", max_length=120)
    signature: str = Field(default="", max_length=256)


class BookingUpdateRequest(BaseModel):
    """Therapist update for session meeting link, private notes, or completion status."""

    booking_status: Literal["confirmed", "completed", "cancelled"] | None = None
    meeting_link: str | None = Field(default=None, max_length=300)
    therapist_notes: str | None = Field(default=None, max_length=1500)


class MessageCreateRequest(BaseModel):
    """In-session chat message payload."""

    content: str = Field(..., min_length=1, max_length=1500)

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty.")
        return stripped
