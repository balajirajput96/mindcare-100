"""Sessions screen: view booked ₹100 consultations, open video links, and chat."""

from __future__ import annotations

import webbrowser
from typing import Any

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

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


class SessionsScreen(Screen):
    """Displays user bookings and provides an in-app session chat panel."""

    def __init__(self, app_ref: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.active_chat_booking_id: int | None = None

        root = BoxLayout(orientation="vertical")
        root.add_widget(
            build_header(
                "My ₹100 Sessions",
                left_text="Back",
                on_left=lambda *_: self.app_ref.go_to("home"),
                right_text="Refresh",
                on_right=lambda *_: self.load_bookings(),
            )
        )

        self.status_lbl = make_label("", font_size=14, color=MUTED_COLOR)
        status_wrap = BoxLayout(size_hint_y=None, height=dp(32), padding=[dp(14), dp(4)])
        status_wrap.add_widget(self.status_lbl)
        root.add_widget(status_wrap)

        scroll = ScrollView()
        self.content_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(14),
            spacing=dp(12),
        )
        self.content_box.bind(minimum_height=self.content_box.setter("height"))

        self.bookings_box = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10))
        self.bookings_box.bind(minimum_height=self.bookings_box.setter("height"))
        self.content_box.add_widget(self.bookings_box)

        # Chat Card (shown when user selects a paid session)
        self.chat_card = CardBox()
        self.chat_title_lbl = make_label("Session Chat", bold=True, font_size=16, color=PRIMARY_COLOR)
        self.chat_messages_lbl = make_label("", font_size=14)
        self.chat_input = make_input("Type your message...")
        self.chat_send_btn = make_button("Send Message", self._send_message, height=42)
        self.chat_close_btn = make_button("Close Chat", lambda *_: self._hide_chat(), bg=MUTED_COLOR, height=38)

        scroll.add_widget(self.content_box)
        root.add_widget(scroll)
        self.add_widget(root)

    def on_pre_enter(self, *_args: Any) -> None:
        self._hide_chat()
        self.load_bookings()

    def load_bookings(self) -> None:
        if not self.app_ref.client.is_authenticated:
            self.app_ref.go_to("auth")
            return
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Loading bookings..."
        run_async(
            self.app_ref.client.list_bookings,
            self._render_bookings,
            self._on_error,
        )

    def _render_bookings(self, bookings: list[dict[str, Any]]) -> None:
        self.bookings_box.clear_widgets()
        if not bookings:
            self.status_lbl.text = "No sessions booked yet."
            return
        self.status_lbl.text = f"{len(bookings)} session(s) found"

        is_therapist = self.app_ref.client.is_therapist
        for b in bookings:
            card = CardBox()
            peer = b["client_name"] if is_therapist else b["therapist_name"]
            card.add_widget(make_label(f"#{b['id']} • {peer}", bold=True, font_size=16, color=PRIMARY_COLOR))
            card.add_widget(
                make_label(
                    f"{b['session_date']} at {b['session_slot']} • ₹{b['amount_inr']}",
                    font_size=14,
                )
            )
            card.add_widget(
                make_label(
                    f"Payment: {b['payment_status'].upper()} | Status: {b['booking_status'].upper()}",
                    font_size=13,
                    color=SUCCESS_COLOR if b["payment_status"] == "paid" else MUTED_COLOR,
                )
            )
            if b.get("concern_note"):
                card.add_widget(make_label(f"Note: {b['concern_note']}", font_size=13, color=MUTED_COLOR))

            if b["payment_status"] == "paid":
                if b.get("meeting_link"):
                    card.add_widget(
                        make_button(
                            "Join Online Video Room",
                            lambda _btn, link=b["meeting_link"]: webbrowser.open(link),
                            bg=ACCENT_COLOR,
                            fg=TEXT_COLOR,
                            height=40,
                        )
                    )
                card.add_widget(
                    make_button(
                        "Open Session Chat",
                        lambda _btn, booking_id=b["id"]: self.open_chat(booking_id),
                        height=40,
                    )
                )
            elif not is_therapist and b["payment_provider"] == "demo":
                card.add_widget(
                    make_button(
                        "Pay ₹100 Now (Demo)",
                        lambda _btn, bid=b["id"], oid=b["payment_order_id"]: self._pay_demo(bid, oid),
                        bg=ACCENT_COLOR,
                        fg=TEXT_COLOR,
                        height=40,
                    )
                )
            self.bookings_box.add_widget(card)

    def _pay_demo(self, booking_id: int, order_id: str) -> None:
        run_async(
            lambda: self.app_ref.client.confirm_payment(booking_id, order_id=order_id),
            lambda _res: self.load_bookings(),
            self._on_error,
        )

    def open_chat(self, booking_id: int) -> None:
        self.active_chat_booking_id = booking_id
        self.chat_card.clear_widgets()
        self.chat_title_lbl.text = f"Session Chat — Booking #{booking_id}"
        self.chat_card.add_widget(self.chat_title_lbl)
        self.chat_card.add_widget(self.chat_messages_lbl)
        self.chat_card.add_widget(self.chat_input)
        self.chat_card.add_widget(self.chat_send_btn)
        self.chat_card.add_widget(self.chat_close_btn)
        if self.chat_card not in self.content_box.children:
            self.content_box.add_widget(self.chat_card)
        self._refresh_chat()

    def _hide_chat(self) -> None:
        self.active_chat_booking_id = None
        if self.chat_card in self.content_box.children:
            self.content_box.remove_widget(self.chat_card)

    def _refresh_chat(self) -> None:
        if not self.active_chat_booking_id:
            return
        bid = self.active_chat_booking_id
        run_async(
            lambda: self.app_ref.client.get_messages(bid),
            self._render_messages,
            self._on_error,
        )

    def _render_messages(self, messages: list[dict[str, Any]]) -> None:
        if not messages:
            self.chat_messages_lbl.text = "No messages yet. Start the conversation below."
            return
        lines = [f"[{m['sender_name']}]: {m['content']}" for m in messages]
        self.chat_messages_lbl.text = "\n\n".join(lines)

    def _send_message(self, *_args: Any) -> None:
        if not self.active_chat_booking_id:
            return
        msg = self.chat_input.text.strip()
        if not msg:
            return
        bid = self.active_chat_booking_id
        self.chat_send_btn.disabled = True
        run_async(
            lambda: self.app_ref.client.send_message(bid, msg),
            lambda _res: self._after_send(),
            self._on_error,
        )

    def _after_send(self) -> None:
        self.chat_send_btn.disabled = False
        self.chat_input.text = ""
        self._refresh_chat()

    def _on_error(self, exc: Exception) -> None:
        self.chat_send_btn.disabled = False
        self.status_lbl.color = ERROR_COLOR
        self.status_lbl.text = str(exc)
