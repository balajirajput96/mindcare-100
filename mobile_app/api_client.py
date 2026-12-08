"""Pure-Python HTTP client and session store shared by the Kivy mobile app."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import requests

try:
    from .config import DEFAULT_API_BASE_URL, SESSION_STORE_PATH
except ImportError:
    from config import DEFAULT_API_BASE_URL, SESSION_STORE_PATH


class ApiError(RuntimeError):
    """Raised when the MindCare backend returns an error or is unreachable."""

    def __init__(self, message: str, status_code: int = 0) -> None:
        super().__init__(message)
        self.status_code = status_code


class MindCareClient:
    """Thread-safe REST client for the MindCare ₹100 FastAPI backend."""

    def __init__(
        self,
        base_url: str = DEFAULT_API_BASE_URL,
        session_path: Path | None = SESSION_STORE_PATH,
        http_session: Any | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.session_path = session_path
        self._http = http_session or requests.Session()
        self.timeout = timeout
        self.token: str = ""
        self.user: dict[str, Any] | None = None
        self.load_session()

    def set_base_url(self, url: str) -> None:
        """Update and persist the backend API base URL."""
        cleaned = url.strip().rstrip("/")
        if not cleaned.startswith(("http://", "https://")):
            raise ValueError("Server URL must start with http:// or https://")
        self.base_url = cleaned
        self.save_session()

    def load_session(self) -> None:
        """Restore persisted auth token, user summary, and server URL if available."""
        if not self.session_path or not self.session_path.exists():
            return
        try:
            data = json.loads(self.session_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(data, dict):
            if data.get("base_url"):
                self.base_url = str(data["base_url"]).rstrip("/")
            self.token = str(data.get("token", ""))
            user = data.get("user")
            self.user = user if isinstance(user, dict) else None

    def save_session(self) -> None:
        """Persist current auth token, user info, and server URL locally."""
        if not self.session_path:
            return
        payload = {
            "base_url": self.base_url,
            "token": self.token,
            "user": self.user,
        }
        try:
            self.session_path.parent.mkdir(parents=True, exist_ok=True)
            self.session_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            pass

    def clear_session(self) -> None:
        """Log out locally without erasing the configured server URL."""
        self.token = ""
        self.user = None
        self.save_session()

    @property
    def is_authenticated(self) -> bool:
        return bool(self.token and self.user)

    @property
    def is_therapist(self) -> bool:
        return bool(self.user and self.user.get("role") == "therapist")

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers: dict[str, str] = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        url = f"{self.base_url}{path}" if self.base_url else path
        try:
            resp = self._http.request(
                method,
                url,
                json=json_body,
                params=params,
                headers=headers,
                timeout=self.timeout,
            )
        except Exception as exc:
            raise ApiError(f"Cannot reach server at {self.base_url}: {exc}") from exc

        try:
            data = resp.json()
        except ValueError:
            data = {}

        if resp.status_code >= 400:
            detail = data.get("detail") if isinstance(data, dict) else None
            raise ApiError(str(detail or f"Request failed ({resp.status_code})"), resp.status_code)
        return data if isinstance(data, dict) else {"data": data}

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def register(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = self._request("POST", "/api/v1/auth/register", json_body=payload)
        self.token = data["access_token"]
        self.user = data["user"]
        self.save_session()
        return data

    def login(self, email: str, password: str) -> dict[str, Any]:
        data = self._request(
            "POST",
            "/api/v1/auth/login",
            json_body={"email": email, "password": password},
        )
        self.token = data["access_token"]
        self.user = data["user"]
        self.save_session()
        return data

    def get_me(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/auth/me")

    def list_therapists(self, query: str = "", language: str = "") -> list[dict[str, Any]]:
        params: dict[str, str] = {}
        if query.strip():
            params["q"] = query.strip()
        if language.strip():
            params["language"] = language.strip()
        data = self._request("GET", "/api/v1/therapists", params=params)
        return list(data.get("therapists", []))

    def get_therapist_dashboard(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/therapists/me/dashboard")

    def update_therapist_profile(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._request("PUT", "/api/v1/therapists/me/profile", json_body=payload)

    def create_booking(
        self,
        *,
        therapist_id: int,
        session_date: str,
        session_slot: str,
        concern_note: str = "",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/bookings",
            json_body={
                "therapist_id": therapist_id,
                "session_date": session_date,
                "session_slot": session_slot,
                "concern_note": concern_note,
            },
        )

    def confirm_payment(
        self,
        booking_id: int,
        *,
        order_id: str = "",
        payment_id: str = "",
        signature: str = "",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/bookings/{booking_id}/confirm-payment",
            json_body={
                "order_id": order_id,
                "payment_id": payment_id,
                "signature": signature,
            },
        )

    def list_bookings(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/api/v1/bookings")
        return list(data.get("bookings", []))

    def update_booking(
        self,
        booking_id: int,
        *,
        booking_status: str | None = None,
        meeting_link: str | None = None,
        therapist_notes: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if booking_status is not None:
            payload["booking_status"] = booking_status
        if meeting_link is not None:
            payload["meeting_link"] = meeting_link
        if therapist_notes is not None:
            payload["therapist_notes"] = therapist_notes
        return self._request("PATCH", f"/api/v1/bookings/{booking_id}", json_body=payload)

    def get_messages(self, booking_id: int) -> list[dict[str, Any]]:
        data = self._request("GET", f"/api/v1/bookings/{booking_id}/messages")
        return list(data.get("messages", []))

    def send_message(self, booking_id: int, content: str) -> dict[str, Any]:
        return self._request(
            "POST",
            f"/api/v1/bookings/{booking_id}/messages",
            json_body={"content": content},
        )
