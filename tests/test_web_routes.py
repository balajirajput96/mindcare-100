"""Tests for web portal, payment page, health check, and privacy policy routes."""

from __future__ import annotations

import datetime as dt
import tempfile
import unittest

from fastapi.testclient import TestClient

from backend.app.main import create_app
from tests.test_api_flow import make_test_settings


class WebRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.app = create_app(make_test_settings(self._tmp.name))
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_health_and_static_web_pages(self) -> None:
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json()["session_price_inr"], 100)

        home = self.client.get("/")
        self.assertEqual(home.status_code, 200)
        self.assertIn("₹100", home.text)
        self.assertIn("Psychologist", home.text)

        privacy = self.client.get("/privacy-policy")
        self.assertEqual(privacy.status_code, 200)
        self.assertIn("Privacy Policy", privacy.text)
        self.assertIn("Tele-MANAS", privacy.text)

    def test_payment_checkout_page(self) -> None:
        self.assertEqual(self.client.get("/pay/999").status_code, 404)

        t = self.client.post(
            "/api/v1/auth/register",
            json={
                "role": "therapist",
                "email": "web.doc@example.com",
                "password": "Password123",
                "full_name": "Dr. Web",
            },
        ).json()
        c = self.client.post(
            "/api/v1/auth/register",
            json={
                "role": "client",
                "email": "web.user@example.com",
                "password": "Password123",
                "full_name": "Web User",
            },
        ).json()
        booking = self.client.post(
            "/api/v1/bookings",
            headers={"Authorization": f"Bearer {c['access_token']}"},
            json={
                "therapist_id": t["user"]["id"],
                "session_date": (dt.date.today() + dt.timedelta(days=1)).isoformat(),
                "session_slot": "10:00 AM",
            },
        ).json()["booking"]

        pay_page = self.client.get(f"/pay/{booking['id']}")
        self.assertEqual(pay_page.status_code, 200)
        self.assertIn("Dr. Web", pay_page.text)
        self.assertIn("₹100", pay_page.text)


if __name__ == "__main__":
    unittest.main()
