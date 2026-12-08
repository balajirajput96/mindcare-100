"""Therapist dashboard screen: manage ₹100 account, profile, slots, and bookings."""

from __future__ import annotations

import webbrowser
from typing import Any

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


class TherapistDashboardScreen(Screen):
    """Dedicated account screen for Psychologists & Therapists (₹100/session)."""

    def __init__(self, app_ref: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.app_ref = app_ref

        root = BoxLayout(orientation="vertical")
        root.add_widget(
            build_header(
                "Therapist Account (₹100)",
                left_text="Directory",
                on_left=lambda *_: self.app_ref.go_to("home"),
                right_text="Logout",
                on_right=lambda *_: self._logout(),
            )
        )

        scroll = ScrollView()
        container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(14),
            spacing=dp(12),
        )
        container.bind(minimum_height=container.setter("height"))

        self.status_lbl = make_label("", font_size=14, color=MUTED_COLOR)
        container.add_widget(self.status_lbl)

        # Stats summary card
        self.stats_card = CardBox()
        self.stats_lbl = make_label("Loading stats...", bold=True, font_size=15, color=PRIMARY_COLOR)
        self.stats_card.add_widget(self.stats_lbl)
        container.add_widget(self.stats_card)

        # Profile management card
        prof_card = CardBox()
        prof_card.add_widget(make_label("My Profile & ₹100 Session Setup", bold=True, font_size=16))
        self.name_input = make_input("Full Name")
        self.title_input = make_input("Title / Designation")
        self.qual_input = make_input("Qualification")
        self.exp_input = make_input("Experience (Years)")
        self.lang_input = make_input("Languages (e.g. Hindi, English)")
        self.spec_input = make_input("Specialization")
        self.slots_input = make_input("Slots (comma-separated, e.g. 10:00 AM, 04:00 PM)")
        self.bio_input = make_input("Bio", multiline=True, height=70)
        self.avail_spinner = Spinner(
            text="Online (Accepting ₹100 Bookings)",
            values=("Online (Accepting ₹100 Bookings)", "Offline (Paused)"),
            size_hint_y=None,
            height=dp(44),
        )
        self.save_btn = make_button("Save Profile", self._save_profile, height=44)

        for w in (
            self.name_input,
            self.title_input,
            self.qual_input,
            self.exp_input,
            self.lang_input,
            self.spec_input,
            self.slots_input,
            self.bio_input,
            self.avail_spinner,
            self.save_btn,
        ):
            prof_card.add_widget(w)
        container.add_widget(prof_card)

        # Incoming bookings
        self.bookings_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.bookings_box.bind(minimum_height=self.bookings_box.setter("height"))
        container.add_widget(make_label("Client Bookings", bold=True, font_size=16))
        container.add_widget(self.bookings_box)

        scroll.add_widget(container)
        root.add_widget(scroll)
        self.add_widget(root)

    def on_pre_enter(self, *_args: Any) -> None:
        if not self.app_ref.client.is_authenticated or not self.app_ref.client.is_therapist:
            self.app_ref.go_to("auth")
            return
        self.load_dashboard()

    def _logout(self) -> None:
        self.app_ref.client.clear_session()
        self.app_ref.go_to("home")

    def load_dashboard(self) -> None:
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Refreshing dashboard..."
        run_async(
            self.app_ref.client.get_therapist_dashboard,
            self._render_dashboard,
            self._on_error,
        )

    def _render_dashboard(self, data: dict[str, Any]) -> None:
        p = data["profile"]
        s = data["stats"]
        self.status_lbl.text = ""
        self.stats_lbl.text = (
            f"Fixed Price: ₹{s['session_price_inr']} / Session\n"
            f"Paid Sessions: {s['total_paid_sessions']}   |   Upcoming: {s['upcoming_sessions']}\n"
            f"Total Earnings: ₹{s['total_earnings_inr']}"
        )

        self.name_input.text = p["full_name"]
        self.title_input.text = p["title"]
        self.qual_input.text = p["qualification"]
        self.exp_input.text = str(p["experience_years"])
        self.lang_input.text = p["languages"]
        self.spec_input.text = p["specialization"]
        self.slots_input.text = ", ".join(p.get("available_slots", []))
        self.bio_input.text = p.get("bio", "")
        self.avail_spinner.text = (
            "Online (Accepting ₹100 Bookings)" if p.get("is_available") else "Offline (Paused)"
        )

        self.bookings_box.clear_widgets()
        bookings = data.get("bookings", [])
        if not bookings:
            self.bookings_box.add_widget(make_label("No client bookings yet.", color=MUTED_COLOR))
            return

        for b in bookings:
            card = CardBox()
            card.add_widget(
                make_label(
                    f"#{b['id']} • {b['client_name']} (₹{b['amount_inr']})",
                    bold=True,
                    font_size=15,
                    color=PRIMARY_COLOR,
                )
            )
            card.add_widget(make_label(f"{b['session_date']} at {b['session_slot']}", font_size=14))
            card.add_widget(
                make_label(
                    f"Payment: {b['payment_status'].upper()} | Status: {b['booking_status'].upper()}",
                    font_size=13,
                    color=SUCCESS_COLOR if b["payment_status"] == "paid" else MUTED_COLOR,
                )
            )
            if b["payment_status"] == "paid":
                if b.get("meeting_link"):
                    card.add_widget(
                        make_button(
                            "Join Video Room",
                            lambda _btn, link=b["meeting_link"]: webbrowser.open(link),
                            bg=ACCENT_COLOR,
                            fg=TEXT_COLOR,
                            height=40,
                        )
                    )
                card.add_widget(
                    make_button(
                        "Open Session Chat",
                        lambda _btn, bid=b["id"]: self._open_chat(bid),
                        height=40,
                    )
                )
                if b["booking_status"] == "confirmed":
                    card.add_widget(
                        make_button(
                            "Mark Completed",
                            lambda _btn, bid=b["id"]: self._mark_completed(bid),
                            bg=MUTED_COLOR,
                            height=38,
                        )
                    )
            self.bookings_box.add_widget(card)

    def _open_chat(self, booking_id: int) -> None:
        sessions_screen = self.app_ref.sm.get_screen("sessions")
        self.app_ref.go_to("sessions")
        sessions_screen.open_chat(booking_id)

    def _mark_completed(self, booking_id: int) -> None:
        run_async(
            lambda: self.app_ref.client.update_booking(booking_id, booking_status="completed"),
            lambda _res: self.load_dashboard(),
            self._on_error,
        )

    def _save_profile(self, *_args: Any) -> None:
        slots = [s.strip() for s in self.slots_input.text.split(",") if s.strip()]
        try:
            exp = max(0, int(self.exp_input.text.strip() or "0"))
        except ValueError:
            exp = 0
        payload = {
            "full_name": self.name_input.text.strip(),
            "title": self.title_input.text.strip(),
            "qualification": self.qual_input.text.strip(),
            "experience_years": exp,
            "languages": self.lang_input.text.strip(),
            "specialization": self.spec_input.text.strip(),
            "available_slots": slots or ["10:00 AM", "04:00 PM"],
            "bio": self.bio_input.text.strip(),
            "is_available": self.avail_spinner.text.startswith("Online"),
        }
        self.save_btn.disabled = True
        run_async(
            lambda: self.app_ref.client.update_therapist_profile(payload),
            self._on_saved,
            self._on_error,
        )

    def _on_saved(self, _res: dict[str, Any]) -> None:
        self.save_btn.disabled = False
        self.status_lbl.color = SUCCESS_COLOR
        self.status_lbl.text = "Profile saved successfully!"
        self.load_dashboard()

    def _on_error(self, exc: Exception) -> None:
        self.save_btn.disabled = False
        self.status_lbl.color = ERROR_COLOR
        self.status_lbl.text = str(exc)
