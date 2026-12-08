"""SQLite database initialization and connection management."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    role TEXT NOT NULL CHECK (role IN ('therapist', 'client')),
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS therapist_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL DEFAULT 'Psychologist & Therapist',
    specialization TEXT NOT NULL DEFAULT 'Anxiety, Stress, Depression & Counseling',
    qualification TEXT NOT NULL DEFAULT 'M.A. / M.Phil Psychology',
    experience_years INTEGER NOT NULL DEFAULT 1,
    languages TEXT NOT NULL DEFAULT 'Hindi, English',
    bio TEXT NOT NULL DEFAULT '',
    available_slots_json TEXT NOT NULL,
    meeting_mode TEXT NOT NULL DEFAULT 'Online Chat & Video',
    session_price_inr INTEGER NOT NULL DEFAULT 100 CHECK (session_price_inr = 100),
    is_available INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    therapist_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_date TEXT NOT NULL,
    session_slot TEXT NOT NULL,
    concern_note TEXT NOT NULL DEFAULT '',
    amount_inr INTEGER NOT NULL DEFAULT 100 CHECK (amount_inr = 100),
    amount_paise INTEGER NOT NULL DEFAULT 10000 CHECK (amount_paise = 10000),
    payment_provider TEXT NOT NULL,
    payment_order_id TEXT NOT NULL,
    payment_id TEXT NOT NULL DEFAULT '',
    payment_status TEXT NOT NULL CHECK (payment_status IN ('pending', 'paid', 'failed')),
    booking_status TEXT NOT NULL CHECK (booking_status IN ('pending_payment', 'confirmed', 'completed', 'cancelled')),
    meeting_link TEXT NOT NULL DEFAULT '',
    therapist_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_slot
ON bookings (therapist_id, session_date, session_slot)
WHERE booking_status IN ('confirmed', 'completed');

CREATE INDEX IF NOT EXISTS idx_bookings_client ON bookings (client_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_bookings_therapist ON bookings (therapist_id, created_at DESC);

CREATE TABLE IF NOT EXISTS session_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
    sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_booking ON session_messages (booking_id, id ASC);
"""


def _open_connection(db_path: str) -> sqlite3.Connection:
    """Open a configured SQLite connection with row factory and foreign keys."""
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: str) -> None:
    """Initialize schema and WAL mode for the SQLite database."""
    conn = _open_connection(db_path)
    try:
        if db_path != ":memory:":
            conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def db_session(db_path: str) -> Iterator[sqlite3.Connection]:
    """Yield a transactional SQLite connection, committing or rolling back safely."""
    conn = _open_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
