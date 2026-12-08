"""Application configuration and fixed ₹100 platform pricing constants."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

FIXED_SESSION_PRICE_INR: int = 100
FIXED_SESSION_PRICE_PAISE: int = FIXED_SESSION_PRICE_INR * 100
DEFAULT_SLOTS: tuple[str, ...] = (
    "10:00 AM",
    "11:30 AM",
    "02:00 PM",
    "04:00 PM",
    "06:00 PM",
    "08:00 PM",
)


@dataclass(frozen=True)
class Settings:
    """Runtime settings loaded from environment variables."""

    env: str
    app_name: str
    secret_key: str
    db_path: str
    cors_origins: list[str]
    payment_mode: str
    razorpay_key_id: str
    razorpay_key_secret: str
    public_url: str
    token_ttl_seconds: int = 60 * 60 * 24 * 7  # 7 days

    @property
    def is_razorpay_enabled(self) -> bool:
        """Return True only when razorpay mode is enabled with valid credentials."""
        return (
            self.payment_mode == "razorpay"
            and bool(self.razorpay_key_id)
            and bool(self.razorpay_key_secret)
        )


def load_settings() -> Settings:
    """Load and validate application settings from environment variables."""
    env = os.environ.get("MINDCARE_ENV", "development").strip().lower()
    default_dev_secret = "mindcare100-dev-only-secret-do-not-use-in-prod"
    secret_key = os.environ.get("MINDCARE_SECRET_KEY", "").strip() or default_dev_secret
    if env == "production" and secret_key == default_dev_secret:
        raise RuntimeError(
            "MINDCARE_SECRET_KEY must be set to a strong secret when MINDCARE_ENV=production."
        )

    base_dir = Path(__file__).resolve().parent.parent
    default_db = str(base_dir / "mindcare100.db")
    db_path = os.environ.get("MINDCARE_DB_PATH", default_db).strip() or default_db

    raw_origins = os.environ.get("MINDCARE_CORS_ORIGINS", "*").strip()
    cors_origins = [o.strip() for o in raw_origins.split(",") if o.strip()] or ["*"]

    payment_mode = os.environ.get("MINDCARE_PAYMENT_MODE", "demo").strip().lower()
    if payment_mode not in {"demo", "razorpay"}:
        payment_mode = "demo"

    return Settings(
        env=env,
        app_name=os.environ.get("MINDCARE_APP_NAME", "MindCare ₹100").strip() or "MindCare ₹100",
        secret_key=secret_key,
        db_path=db_path,
        cors_origins=cors_origins,
        payment_mode=payment_mode,
        razorpay_key_id=os.environ.get("RAZORPAY_KEY_ID", "").strip(),
        razorpay_key_secret=os.environ.get("RAZORPAY_KEY_SECRET", "").strip(),
        public_url=os.environ.get("MINDCARE_PUBLIC_URL", "http://127.0.0.1:8000").strip().rstrip("/"),
    )
