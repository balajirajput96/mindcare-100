"""End-to-end API workflow tests for MindCare ₹100."""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


def make_test_settings(tmp_dir: str, **overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "env": "development",
        "app_name": "MindCare ₹100 Test",
        "secret_key": "test-secret-key-for-mindcare100",
        "db_path": str(Path(tmp_dir) / "test_mindcare.db"),
        "cors_origins": ["*"],
        "payment_mode": "demo",
        "razorpay_key_id": "",
        "razorpay_key_secret": "",
        "public_url": "http://testserver",
    }
    defaults.update(overrides)
    return Settings(**defaults)  # type: ignore[arg-type]


class ApiFlowTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.settings = make_test_settings(self._tmp.name)
        self.app = create_app(self.settings)
        self.client = TestClient(self.app)
        self.tomorrow = (dt.date.today() + dt.timedelta(days=1)).isoformat()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _register_therapist(self, email: str = "dr.asha@example.com") -> dict:
        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "role": "therapist",
                "email": email,
                "password": "Password123",
                "full_name": "Dr. Asha Nair",
                "phone": "9876543210",
                "title": "Clinical Psychologist",
                "specialization": "Anxiety, Stress, Depression",
                "qualification": "M.Phil Clinical Psychology",
                "experience_years": 5,
                "languages": "Hindi, English",
                "bio": "Compassionate CBT specialist.",
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        return resp.json()

    def _register_client(self, email: str = "rohit@example.com", name: str = "Rohit Kumar") -> dict:
        resp = self.client.post(
            "/api/v1/auth/register",
            json={
                "role": "client",
                "email": email,
                "password": "Password123",
                "full_name": name,
            },
        )
        self.assertEqual(resp.status_code, 201, resp.text)
        return resp.json()

    def test_therapist_and_client_full_100_inr_session_flow(self) -> None:
        t_auth = self._register_therapist()
        t_headers = {"Authorization": f"Bearer {t_auth['access_token']}"}
        therapist_id = t_auth["user"]["id"]
        self.assertEqual(t_auth["therapist_profile"]["session_price_inr"], 100)

        # Duplicate email rejected
        dup = self.client.post(
            "/api/v1/auth/register",
            json={
                "role": "therapist",
                "email": "dr.asha@example.com",
                "password": "Password123",
                "full_name": "Duplicate",
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Therapist login and profile update
        login_resp = self.client.post(
            "/api/v1/auth/login",
            json={"email": "dr.asha@example.com", "password": "Password123"},
        )
        self.assertEqual(login_resp.status_code, 200)

        upd = self.client.put(
            "/api/v1/therapists/me/profile",
            headers=t_headers,
            json={
                "available_slots": ["10:00 AM", "04:00 PM"],
                "bio": "Updated CBT & Mindfulness bio",
            },
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.json()["profile"]["session_price_inr"], 100)
        self.assertEqual(upd.json()["profile"]["available_slots"], ["10:00 AM", "04:00 PM"])

        # Public therapist directory search
        listing = self.client.get("/api/v1/therapists?q=CBT&language=Hindi")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(listing.json()["session_price_inr"], 100)
        self.assertEqual(listing.json()["count"], 1)

        # Client registers and books ₹100 session
        c_auth = self._register_client()
        c_headers = {"Authorization": f"Bearer {c_auth['access_token']}"}

        # Client cannot access therapist dashboard
        self.assertEqual(
            self.client.get("/api/v1/therapists/me/dashboard", headers=c_headers).status_code,
            403,
        )

        # Self-booking is forbidden
        self.assertEqual(
            self.client.post(
                "/api/v1/bookings",
                headers=t_headers,
                json={
                    "therapist_id": therapist_id,
                    "session_date": self.tomorrow,
                    "session_slot": "10:00 AM",
                },
            ).status_code,
            400,
        )

        # Create ₹100 booking
        book_resp = self.client.post(
            "/api/v1/bookings",
            headers=c_headers,
            json={
                "therapist_id": therapist_id,
                "session_date": self.tomorrow,
                "session_slot": "10:00 AM",
                "concern_note": "Work stress and sleep issues",
            },
        )
        self.assertEqual(book_resp.status_code, 201, book_resp.text)
        booking = book_resp.json()["booking"]
        order = book_resp.json()["payment_order"]
        self.assertEqual(booking["amount_inr"], 100)
        self.assertEqual(booking["amount_paise"], 10000)
        self.assertEqual(booking["payment_status"], "pending")

        # Chat blocked before ₹100 payment
        self.assertEqual(
            self.client.get(f"/api/v1/bookings/{booking['id']}/messages", headers=c_headers).status_code,
            402,
        )

        # Second client creates pending booking on same slot before confirmation (race condition check)
        c2_auth = self._register_client("neha@example.com", "Neha Singh")
        c2_headers = {"Authorization": f"Bearer {c2_auth['access_token']}"}
        race_book = self.client.post(
            "/api/v1/bookings",
            headers=c2_headers,
            json={
                "therapist_id": therapist_id,
                "session_date": self.tomorrow,
                "session_slot": "10:00 AM",
            },
        )
        self.assertEqual(race_book.status_code, 201)

        # First client confirms ₹100 payment
        pay_resp = self.client.post(
            f"/api/v1/bookings/{booking['id']}/confirm-payment",
            headers=c_headers,
            json={"order_id": order["order_id"]},
        )
        self.assertEqual(pay_resp.status_code, 200, pay_resp.text)
        confirmed = pay_resp.json()["booking"]
        self.assertEqual(confirmed["payment_status"], "paid")
        self.assertEqual(confirmed["booking_status"], "confirmed")
        self.assertTrue(confirmed["meeting_link"].startswith("https://meet.jit.si/"))

        # Second client trying to confirm same slot must get 409 Conflict
        race_confirm = self.client.post(
            f"/api/v1/bookings/{race_book.json()['booking']['id']}/confirm-payment",
            headers=c2_headers,
            json={"order_id": race_book.json()["payment_order"]["order_id"]},
        )
        self.assertEqual(race_confirm.status_code, 409)

        # Unrelated user cannot view booking or messages
        self.assertEqual(
            self.client.get(f"/api/v1/bookings/{booking['id']}", headers=c2_headers).status_code,
            403,
        )

        # In-session chat between client and therapist
        msg1 = self.client.post(
            f"/api/v1/bookings/{booking['id']}/messages",
            headers=c_headers,
            json={"content": "Hello Doctor, I have trouble sleeping."},
        )
        self.assertEqual(msg1.status_code, 201)

        msg2 = self.client.post(
            f"/api/v1/bookings/{booking['id']}/messages",
            headers=t_headers,
            json={"content": "Hi Rohit, let's discuss your routine today."},
        )
        self.assertEqual(msg2.status_code, 201)

        thread = self.client.get(f"/api/v1/bookings/{booking['id']}/messages", headers=c_headers)
        self.assertEqual(thread.status_code, 200)
        self.assertEqual(len(thread.json()["messages"]), 2)

        # Therapist marks completed & checks ₹100 earnings dashboard
        patch_resp = self.client.patch(
            f"/api/v1/bookings/{booking['id']}",
            headers=t_headers,
            json={"booking_status": "completed", "therapist_notes": "Follow-up in 1 week"},
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["booking"]["booking_status"], "completed")

        dash = self.client.get("/api/v1/therapists/me/dashboard", headers=t_headers)
        self.assertEqual(dash.status_code, 200)
        stats = dash.json()["stats"]
        self.assertEqual(stats["total_paid_sessions"], 1)
        self.assertEqual(stats["completed_sessions"], 1)
        self.assertEqual(stats["total_earnings_inr"], 100)

    def test_razorpay_order_and_signature_verification(self) -> None:
        rzp_settings = make_test_settings(
            self._tmp.name,
            db_path=str(Path(self._tmp.name) / "rzp.db"),
            payment_mode="razorpay",
            razorpay_key_id="rzp_test_12345",
            razorpay_key_secret="rzp_secret_67890",
        )
        rzp_app = create_app(rzp_settings)
        rzp_client = TestClient(rzp_app)

        t_resp = rzp_client.post(
            "/api/v1/auth/register",
            json={
                "role": "therapist",
                "email": "therapist@rzp.com",
                "password": "Password123",
                "full_name": "Dr. Meera",
            },
        )
        c_resp = rzp_client.post(
            "/api/v1/auth/register",
            json={
                "role": "client",
                "email": "client@rzp.com",
                "password": "Password123",
                "full_name": "Amit",
            },
        )
        t_id = t_resp.json()["user"]["id"]
        c_headers = {"Authorization": f"Bearer {c_resp.json()['access_token']}"}

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"id": "order_rzp_mock_100", "amount": 10000, "currency": "INR"}

        with patch("backend.app.payment.requests.post", return_value=mock_resp) as post_mock:
            b_resp = rzp_client.post(
                "/api/v1/bookings",
                headers=c_headers,
                json={
                    "therapist_id": t_id,
                    "session_date": self.tomorrow,
                    "session_slot": "10:00 AM",
                },
            )
        self.assertEqual(b_resp.status_code, 201)
        self.assertEqual(post_mock.call_args.kwargs["json"]["amount"], 10000)
        booking_id = b_resp.json()["booking"]["id"]

        # Invalid signature fails
        bad_pay = rzp_client.post(
            f"/api/v1/bookings/{booking_id}/confirm-payment",
            headers=c_headers,
            json={
                "order_id": "order_rzp_mock_100",
                "payment_id": "pay_rzp_111",
                "signature": "bad-signature",
            },
        )
        self.assertEqual(bad_pay.status_code, 400)

        # Valid HMAC-SHA256 signature succeeds
        valid_sig = hmac.new(
            b"rzp_secret_67890",
            b"order_rzp_mock_100|pay_rzp_111",
            hashlib.sha256,
        ).hexdigest()
        ok_pay = rzp_client.post(
            f"/api/v1/bookings/{booking_id}/confirm-payment",
            headers=c_headers,
            json={
                "order_id": "order_rzp_mock_100",
                "payment_id": "pay_rzp_111",
                "signature": valid_sig,
            },
        )
        self.assertEqual(ok_pay.status_code, 200)
        self.assertEqual(ok_pay.json()["booking"]["payment_status"], "paid")


if __name__ == "__main__":
    unittest.main()
