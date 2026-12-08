"""Database repository helpers for users, therapists, bookings, and session messages."""

from __future__ import annotations

import datetime as dt
import json
import secrets
import sqlite3
from typing import Any

from .config import DEFAULT_SLOTS, FIXED_SESSION_PRICE_INR, FIXED_SESSION_PRICE_PAISE


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def row_to_user(row: sqlite3.Row) -> dict[str, Any]:
    """Serialize a user database row without exposing password_hash."""
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "phone": row["phone"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def row_to_therapist(row: sqlite3.Row) -> dict[str, Any]:
    """Serialize a joined user + therapist_profiles row."""
    try:
        slots = json.loads(row["available_slots_json"])
    except (TypeError, ValueError):
        slots = list(DEFAULT_SLOTS)
    return {
        "id": row["id"],
        "email": row["email"],
        "full_name": row["full_name"],
        "phone": row["phone"],
        "title": row["title"],
        "specialization": row["specialization"],
        "qualification": row["qualification"],
        "experience_years": row["experience_years"],
        "languages": row["languages"],
        "bio": row["bio"],
        "available_slots": slots,
        "meeting_mode": row["meeting_mode"],
        "session_price_inr": FIXED_SESSION_PRICE_INR,
        "is_available": bool(row["is_available"]),
        "updated_at": row["updated_at"],
    }


def row_to_booking(row: sqlite3.Row) -> dict[str, Any]:
    """Serialize a joined booking row with client and therapist metadata."""
    return {
        "id": row["id"],
        "client_id": row["client_id"],
        "client_name": row["client_name"],
        "client_email": row["client_email"],
        "therapist_id": row["therapist_id"],
        "therapist_name": row["therapist_name"],
        "therapist_title": row["therapist_title"],
        "session_date": row["session_date"],
        "session_slot": row["session_slot"],
        "concern_note": row["concern_note"],
        "amount_inr": row["amount_inr"],
        "amount_paise": row["amount_paise"],
        "payment_provider": row["payment_provider"],
        "payment_order_id": row["payment_order_id"],
        "payment_id": row["payment_id"],
        "payment_status": row["payment_status"],
        "booking_status": row["booking_status"],
        "meeting_link": row["meeting_link"],
        "therapist_notes": row["therapist_notes"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def get_user_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def create_user_account(
    conn: sqlite3.Connection,
    *,
    email: str,
    full_name: str,
    phone: str,
    role: str,
    password_hash: str,
    title: str,
    specialization: str,
    qualification: str,
    experience_years: int,
    languages: str,
    bio: str,
) -> sqlite3.Row:
    """Create a user record and, for therapists, their ₹100 profile."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO users (email, full_name, phone, role, password_hash, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (email, full_name, phone, role, password_hash, now),
    )
    user_id = cur.lastrowid
    if role == "therapist":
        conn.execute(
            """
            INSERT INTO therapist_profiles (
                user_id, title, specialization, qualification, experience_years,
                languages, bio, available_slots_json, meeting_mode,
                session_price_inr, is_available, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                user_id,
                title or "Psychologist & Therapist",
                specialization or "Anxiety, Stress, Depression & Counseling",
                qualification or "Certified Psychologist",
                experience_years,
                languages or "Hindi, English",
                bio,
                json.dumps(list(DEFAULT_SLOTS)),
                "Online Chat & Video",
                FIXED_SESSION_PRICE_INR,
                now,
            ),
        )
    row = get_user_by_id(conn, int(user_id))
    assert row is not None
    return row


def list_therapists(
    conn: sqlite3.Connection,
    *,
    query: str = "",
    language: str = "",
    available_only: bool = True,
) -> list[dict[str, Any]]:
    """Fetch therapists matching optional search query, language, and availability."""
    sql = """
        SELECT u.id, u.email, u.full_name, u.phone,
               tp.title, tp.specialization, tp.qualification, tp.experience_years,
               tp.languages, tp.bio, tp.available_slots_json, tp.meeting_mode,
               tp.session_price_inr, tp.is_available, tp.updated_at
        FROM users u
        JOIN therapist_profiles tp ON tp.user_id = u.id
        WHERE u.role = 'therapist'
    """
    params: list[Any] = []
    if available_only:
        sql += " AND tp.is_available = 1"
    if query.strip():
        like = f"%{query.strip()}%"
        sql += (
            " AND (u.full_name LIKE ? OR tp.title LIKE ? OR tp.specialization LIKE ? "
            "OR tp.qualification LIKE ? OR tp.bio LIKE ?)"
        )
        params.extend([like, like, like, like, like])
    if language.strip():
        sql += " AND tp.languages LIKE ?"
        params.append(f"%{language.strip()}%")
    sql += " ORDER BY tp.is_available DESC, tp.experience_years DESC, u.id DESC"

    rows = conn.execute(sql, params).fetchall()
    return [row_to_therapist(r) for r in rows]


def get_therapist_by_id(conn: sqlite3.Connection, therapist_id: int) -> dict[str, Any] | None:
    """Return a single therapist profile joined with user fields, or None."""
    row = conn.execute(
        """
        SELECT u.id, u.email, u.full_name, u.phone,
               tp.title, tp.specialization, tp.qualification, tp.experience_years,
               tp.languages, tp.bio, tp.available_slots_json, tp.meeting_mode,
               tp.session_price_inr, tp.is_available, tp.updated_at
        FROM users u
        JOIN therapist_profiles tp ON tp.user_id = u.id
        WHERE u.id = ? AND u.role = 'therapist'
        """,
        (therapist_id,),
    ).fetchone()
    return row_to_therapist(row) if row else None


def update_therapist_profile(
    conn: sqlite3.Connection,
    therapist_id: int,
    updates: dict[str, Any],
) -> dict[str, Any] | None:
    """Update therapist name and/or profile fields while keeping ₹100 price locked."""
    now = utc_now_iso()
    if "full_name" in updates and updates["full_name"] is not None:
        conn.execute(
            "UPDATE users SET full_name = ? WHERE id = ?",
            (updates["full_name"], therapist_id),
        )

    profile_columns: dict[str, Any] = {}
    simple_fields = (
        "title",
        "specialization",
        "qualification",
        "experience_years",
        "languages",
        "bio",
        "meeting_mode",
    )
    for field in simple_fields:
        if field in updates and updates[field] is not None:
            profile_columns[field] = updates[field]
    if "available_slots" in updates and updates["available_slots"] is not None:
        profile_columns["available_slots_json"] = json.dumps(updates["available_slots"])
    if "is_available" in updates and updates["is_available"] is not None:
        profile_columns["is_available"] = 1 if updates["is_available"] else 0

    if profile_columns:
        profile_columns["updated_at"] = now
        assignments = ", ".join(f"{col} = ?" for col in profile_columns)
        values = list(profile_columns.values()) + [therapist_id]
        conn.execute(
            f"UPDATE therapist_profiles SET {assignments} WHERE user_id = ?",
            values,
        )

    return get_therapist_by_id(conn, therapist_id)


def is_slot_booked(
    conn: sqlite3.Connection,
    therapist_id: int,
    session_date: str,
    session_slot: str,
) -> bool:
    """Return True if an active confirmed/completed booking already holds this slot."""
    row = conn.execute(
        """
        SELECT 1 FROM bookings
        WHERE therapist_id = ? AND session_date = ? AND session_slot = ?
          AND booking_status IN ('confirmed', 'completed')
        """,
        (therapist_id, session_date, session_slot),
    ).fetchone()
    return row is not None


def create_booking_record(
    conn: sqlite3.Connection,
    *,
    client_id: int,
    therapist_id: int,
    session_date: str,
    session_slot: str,
    concern_note: str,
    payment_provider: str,
    payment_order_id: str,
) -> dict[str, Any]:
    """Insert a pending ₹100 booking row and return its serialized view."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO bookings (
            client_id, therapist_id, session_date, session_slot, concern_note,
            amount_inr, amount_paise, payment_provider, payment_order_id,
            payment_status, booking_status, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', 'pending_payment', ?, ?)
        """,
        (
            client_id,
            therapist_id,
            session_date,
            session_slot,
            concern_note,
            FIXED_SESSION_PRICE_INR,
            FIXED_SESSION_PRICE_PAISE,
            payment_provider,
            payment_order_id,
            now,
            now,
        ),
    )
    booking = get_booking_by_id(conn, int(cur.lastrowid))
    assert booking is not None
    return booking


def get_booking_by_id(conn: sqlite3.Connection, booking_id: int) -> dict[str, Any] | None:
    """Fetch a single booking joined with client and therapist details."""
    row = conn.execute(
        """
        SELECT b.*,
               c.full_name AS client_name, c.email AS client_email,
               t.full_name AS therapist_name, tp.title AS therapist_title
        FROM bookings b
        JOIN users c ON c.id = b.client_id
        JOIN users t ON t.id = b.therapist_id
        JOIN therapist_profiles tp ON tp.user_id = t.id
        WHERE b.id = ?
        """,
        (booking_id,),
    ).fetchone()
    return row_to_booking(row) if row else None


def list_bookings_for_user(
    conn: sqlite3.Connection,
    user_id: int,
    role: str,
) -> list[dict[str, Any]]:
    """List bookings where the user is either the therapist or the client."""
    col = "b.therapist_id" if role == "therapist" else "b.client_id"
    rows = conn.execute(
        f"""
        SELECT b.*,
               c.full_name AS client_name, c.email AS client_email,
               t.full_name AS therapist_name, tp.title AS therapist_title
        FROM bookings b
        JOIN users c ON c.id = b.client_id
        JOIN users t ON t.id = b.therapist_id
        JOIN therapist_profiles tp ON tp.user_id = t.id
        WHERE {col} = ?
        ORDER BY b.created_at DESC, b.id DESC
        """,
        (user_id,),
    ).fetchall()
    return [row_to_booking(r) for r in rows]


def mark_booking_paid(
    conn: sqlite3.Connection,
    booking_id: int,
    payment_id: str,
) -> dict[str, Any]:
    """Confirm a ₹100 booking payment and provision a unique online meeting link."""
    now = utc_now_iso()
    existing = get_booking_by_id(conn, booking_id)
    assert existing is not None
    meeting_link = existing["meeting_link"] or (
        f"https://meet.jit.si/MindCare100-Session-{booking_id}-{secrets.token_hex(4)}"
    )
    conn.execute(
        """
        UPDATE bookings
        SET payment_id = ?,
            payment_status = 'paid',
            booking_status = 'confirmed',
            meeting_link = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (payment_id, meeting_link, now, booking_id),
    )
    updated = get_booking_by_id(conn, booking_id)
    assert updated is not None
    return updated


def update_booking_details(
    conn: sqlite3.Connection,
    booking_id: int,
    *,
    booking_status: str | None = None,
    meeting_link: str | None = None,
    therapist_notes: str | None = None,
) -> dict[str, Any] | None:
    """Allow a therapist to update booking status, meeting URL, or session notes."""
    updates: dict[str, Any] = {}
    if booking_status is not None:
        updates["booking_status"] = booking_status
    if meeting_link is not None:
        updates["meeting_link"] = meeting_link.strip()
    if therapist_notes is not None:
        updates["therapist_notes"] = therapist_notes.strip()
    if updates:
        updates["updated_at"] = utc_now_iso()
        assignments = ", ".join(f"{col} = ?" for col in updates)
        values = list(updates.values()) + [booking_id]
        conn.execute(f"UPDATE bookings SET {assignments} WHERE id = ?", values)
    return get_booking_by_id(conn, booking_id)


def list_session_messages(conn: sqlite3.Connection, booking_id: int) -> list[dict[str, Any]]:
    """Return ordered chat messages for a confirmed booking."""
    rows = conn.execute(
        """
        SELECT m.id, m.booking_id, m.sender_id, u.full_name AS sender_name, u.role AS sender_role,
               m.content, m.created_at
        FROM session_messages m
        JOIN users u ON u.id = m.sender_id
        WHERE m.booking_id = ?
        ORDER BY m.id ASC
        """,
        (booking_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def create_session_message(
    conn: sqlite3.Connection,
    *,
    booking_id: int,
    sender_id: int,
    content: str,
) -> dict[str, Any]:
    """Persist an in-session chat message and return the enriched message dict."""
    now = utc_now_iso()
    cur = conn.execute(
        """
        INSERT INTO session_messages (booking_id, sender_id, content, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (booking_id, sender_id, content, now),
    )
    row = conn.execute(
        """
        SELECT m.id, m.booking_id, m.sender_id, u.full_name AS sender_name, u.role AS sender_role,
               m.content, m.created_at
        FROM session_messages m
        JOIN users u ON u.id = m.sender_id
        WHERE m.id = ?
        """,
        (cur.lastrowid,),
    ).fetchone()
    assert row is not None
    return dict(row)
