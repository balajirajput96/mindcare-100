"""Booking screen: select date & slot and complete ₹100 payment."""

from __future__ import annotations

import datetime as dt
import webbrowser
from typing import Any
from urllib.parse import quote

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner

from .styles import (
    ACCENT_COLOR,
    ERROR_COLOR,
    MUTED_COLOR,
    PRIMARY_COLOR,
    SUCCESS_COLOR,
    TEXT_COLOR,
    CardBox,
    build_header,
    make_button,
    make_input,
    make_label,
    run_async,
)


class BookingScreen(Screen):
    """Allows a client to book a ₹100 consultation slot and complete payment."""

    def __init__(self, app_ref: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.active_booking: dict[str, Any] | None = None
        self.active_order: dict[str, Any] | None = None

        root = BoxLayout(orientation="vertical")
        root.add_widget(
            build_header(
                "Book ₹100 Session",
                left_text="Back",
                on_left=lambda *_: self.app_ref.go_to("home"),
            )
        )

        scroll = ScrollView()
        box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(16),
            spacing=dp(12),
        )
        box.bind(minimum_height=box.setter("height"))

        self.therapist_lbl = make_label("", bold=True, font_size=17, color=PRIMARY_COLOR)
        self.meta_lbl = make_label("", font_size=14, color=MUTED_COLOR)
        self.status_lbl = make_label("", font_size=14, color=ERROR_COLOR)

        card = CardBox()
        card.add_widget(self.therapist_lbl)
        card.add_widget(self.meta_lbl)
        card.add_widget(make_label("Session Date (YYYY-MM-DD)", bold=True, font_size=14))
        self.date_input = make_input("YYYY-MM-DD", text=dt.date.today().isoformat())
        card.add_widget(self.date_input)

        card.add_widget(make_label("Time Slot", bold=True, font_size=14))
        self.slot_spinner = Spinner(text="10:00 AM", values=("10:00 AM",), size_hint_y=None, height=dp(44))
        card.add_widget(self.slot_spinner)

        card.add_widget(make_label("Concern Note (Optional)", bold=True, font_size=14))
        self.note_input = make_input("Briefly describe what you want to discuss...", multiline=True, height=70)
        card.add_widget(self.note_input)

        self.book_btn = make_button("Create ₹100 Booking", self._create_booking, height=46)
        card.add_widget(self.book_btn)

        self.pay_btn = make_button(
            "Complete ₹100 Payment",
            self._complete_payment,
            bg=ACCENT_COLOR,
            fg=TEXT_COLOR,
            height=46,
        )
        self.pay_btn.disabled = True
        card.add_widget(self.pay_btn)

        box.add_widget(card)
        box.add_widget(self.status_lbl)
        scroll.add_widget(box)
        root.add_widget(scroll)
        self.add_widget(root)

    def on_pre_enter(self, *_args: Any) -> None:
        self.active_booking = None
        self.active_order = None
        self.pay_btn.disabled = True
        self.book_btn.disabled = False
        self.status_lbl.text = ""
        self.date_input.text = dt.date.today().isoformat()

        therapist = self.app_ref.selected_therapist
        if not therapist:
            self.therapist_lbl.text = "No therapist selected."
            self.book_btn.disabled = True
            return

        self.therapist_lbl.text = f"{therapist['full_name']} • ₹{therapist['session_price_inr']}"
        self.meta_lbl.text = f"{therapist['title']} • {therapist['languages']}"
        slots = therapist.get("available_slots") or ["10:00 AM"]
        self.slot_spinner.values = tuple(slots)
        self.slot_spinner.text = slots[0]

    def _create_booking(self, *_args: Any) -> None:
        therapist = self.app_ref.selected_therapist
        if not therapist:
            return
        self.book_btn.disabled = True
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Creating ₹100 booking order..."

        run_async(
            lambda: self.app_ref.client.create_booking(
                therapist_id=therapist["id"],
                session_date=self.date_input.text.strip(),
                session_slot=self.slot_spinner.text.strip(),
                concern_note=self.note_input.text.strip(),
            ),
            self._on_booking_created,
            self._on_error,
        )

    def _on_booking_created(self, data: dict[str, Any]) -> None:
        self.active_booking = data["booking"]
        self.active_order = data["payment_order"]
        self.pay_btn.disabled = False
        provider = self.active_order.get("provider", "demo")
        self.status_lbl.color = PRIMARY_COLOR
        self.status_lbl.text = (
            f"Booking #{self.active_booking['id']} created ({provider.upper()}). Tap Complete ₹100 Payment."
        )

    def _complete_payment(self, *_args: Any) -> None:
        if not self.active_booking or not self.active_order:
            return
        provider = self.active_order.get("provider", "demo")
        if provider == "razorpay":
            token = quote(self.app_ref.client.token, safe="")
            url = f"{self.app_ref.client.base_url}/pay/{self.active_booking['id']}#token={token}"
            webbrowser.open(url)
            self.status_lbl.color = PRIMARY_COLOR
            self.status_lbl.text = "Opened Razorpay ₹100 Checkout in your browser. Check My Sessions once paid."
            return

        self.pay_btn.disabled = True
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Verifying ₹100 demo payment..."
        run_async(
            lambda: self.app_ref.client.confirm_payment(
                self.active_booking["id"],
                order_id=self.active_order["order_id"],
            ),
            self._on_paid,
            self._on_error,
        )

    def _on_paid(self, _data: dict[str, Any]) -> None:
        self.status_lbl.color = SUCCESS_COLOR
        self.status_lbl.text = "₹100 Payment Confirmed! Opening My Sessions..."
        self.app_ref.go_to("sessions")

    def _on_error(self, exc: Exception) -> None:
        self.book_btn.disabled = False
        self.pay_btn.disabled = self.active_booking is None
        self.status_lbl.color = ERROR_COLOR
        self.status_lbl.text = str(exc)
