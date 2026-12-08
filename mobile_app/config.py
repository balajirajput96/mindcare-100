"""Configuration constants for the MindCare ₹100 Kivy Android app."""

from __future__ import annotations

import os
from pathlib import Path

APP_NAME = "MindCare ₹100"
SESSION_PRICE_INR = 100
DEFAULT_API_BASE_URL = os.environ.get("MINDCARE_API_URL", "http://10.0.2.2:8000").rstrip("/")
SESSION_STORE_PATH = Path(__file__).resolve().parent / ".session.json"
