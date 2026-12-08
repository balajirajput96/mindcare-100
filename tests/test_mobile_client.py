"""Integration tests for mobile_app.api_client.MindCareClient."""

from __future__ import annotations

import datetime as dt
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.main import create_app
from mobile_app.api_client import ApiError, MindCareClient
from tests.test_api_flow import make_test_settings


class _TestClientAdapter:
    """Adapts FastAPI TestClient.request to match requests.Session.request."""

    def __init__(self, test_client: TestClient) -> None:
        self._tc = test_client

    def request(self, method: str, url: str, **kwargs: object):
        kwargs.pop("timeout", None)
        path = "/" + url.split("://", 1)[1].split("/", 1)[1] if "://" in url else url
        return self._tc.request(method, path, **kwargs)


class MobileClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.app = create_app(make_test_settings(self._tmp.name))
        self.tc = TestClient(self.app)
        self.session_file = Path(self._tmp.name) / "mobile_session.json"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _new_mobile_client(self) -> MindCareClient:
        return MindCareClient(
            base_url="http://testserver",
            session_path=self.session_file,
            http_session=_TestClientAdapter(self.tc),
        )

    def test_mobile_client_persistence_and_booking_workflow(self) -> None:
        therapist_client = self._new_mobile_client()
        therapist_client.register(
            {
                "role": "therapist",
                "email": "kivy.doc@example.com",
                "password": "Password123",
                "full_name": "Dr. Kivy",
                "specialization": "Stress Management",
            }
        )
        self.assertTrue(therapist_client.is_authenticated)
        self.assertTrue(therapist_client.is_therapist)

        # Verify session restores from disk
        restored = self._new_mobile_client()
        self.assertTrue(restored.is_authenticated)
        self.assertEqual(restored.user["email"], "kivy.doc@example.com")  # type: ignore[index]
        dash = restored.get_therapist_dashboard()
        self.assertEqual(dash["profile"]["session_price_inr"], 100)

        # Clearing session keeps server URL
        restored.clear_session()
        self.assertFalse(restored.is_authenticated)
        self.assertEqual(restored.base_url, "http://testserver")

        # Client registers, lists therapists, books ₹100 session, pays, chats
        patient_client = self._new_mobile_client()
        patient_client.register(
            {
                "role": "client",
                "email": "kivy.user@example.com",
                "password": "Password123",
                "full_name": "Kiran",
            }
        )
        therapists = patient_client.list_therapists(query="Stress")
        self.assertEqual(len(therapists), 1)
        t_id = therapists[0]["id"]

        created = patient_client.create_booking(
            therapist_id=t_id,
            session_date=(dt.date.today() + dt.timedelta(days=1)).isoformat(),
            session_slot="10:00 AM",
            concern_note="Exam anxiety",
        )
        bid = created["booking"]["id"]
        oid = created["payment_order"]["order_id"]

        confirmed = patient_client.confirm_payment(bid, order_id=oid)
        self.assertEqual(confirmed["booking"]["payment_status"], "paid")

        patient_client.send_message(bid, "Hello from Android client!")
        msgs = patient_client.get_messages(bid)
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["content"], "Hello from Android client!")

        with self.assertRaises(ValueError):
            patient_client.set_base_url("invalid-url")

        with self.assertRaises(ApiError):
            patient_client.login("kivy.user@example.com", "wrong-password")


if __name__ == "__main__":
    unittest.main()
