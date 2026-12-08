"""Home screen: browse online Psychologists & Therapists (₹100/session)."""

from __future__ import annotations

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
    TEXT_COLOR,
    CardBox,
    build_header,
    make_button,
    make_input,
    make_label,
    run_async,
)


class HomeScreen(Screen):
    """Online directory of Psychologists & Therapists with ₹100 session booking."""

    def __init__(self, app_ref: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.app_ref = app_ref

        self.root_layout = BoxLayout(orientation="vertical")
        self.header_slot = BoxLayout(size_hint_y=None, height=dp(56))
        self.root_layout.add_widget(self.header_slot)

        controls = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(14), dp(10)],
            spacing=dp(8),
        )
        controls.bind(minimum_height=controls.setter("height"))

        self.search_input = make_input("Search specialization or therapist name...")
        search_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        search_row.add_widget(self.search_input)
        btn_search = make_button("Search", lambda *_: self.load_therapists(), height=44)
        btn_search.size_hint_x = 0.3
        search_row.add_widget(btn_search)
        controls.add_widget(search_row)

        self.action_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
        controls.add_widget(self.action_row)

        self.status_lbl = make_label("Loading online therapists (₹100/session)...", color=MUTED_COLOR, font_size=14)
        controls.add_widget(self.status_lbl)

        self.root_layout.add_widget(controls)

        scroll = ScrollView()
        self.list_box = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=[dp(14), dp(4), dp(14), dp(18)],
            spacing=dp(12),
        )
        self.list_box.bind(minimum_height=self.list_box.setter("height"))
        scroll.add_widget(self.list_box)
        self.root_layout.add_widget(scroll)
        self.add_widget(self.root_layout)

    def on_pre_enter(self, *_args: Any) -> None:
        self._refresh_header_and_actions()
        self.load_therapists()

    def _refresh_header_and_actions(self) -> None:
        self.header_slot.clear_widgets()
        self.action_row.clear_widgets()
        client = self.app_ref.client

        if client.is_authenticated:
            self.header_slot.add_widget(
                build_header(
                    "MindCare ₹100",
                    left_text="Sessions",
                    on_left=lambda *_: self.app_ref.go_to("sessions"),
                    right_text="Logout",
                    on_right=lambda *_: self._logout(),
                )
            )
            if client.is_therapist:
                self.action_row.add_widget(
                    make_button(
                        "My Therapist Account",
                        lambda *_: self.app_ref.go_to("therapist_dashboard"),
                        bg=ACCENT_COLOR,
                        fg=TEXT_COLOR,
                        height=40,
                    )
                )
        else:
            self.header_slot.add_widget(
                build_header(
                    "MindCare ₹100",
                    right_text="Login / Signup",
                    on_right=lambda *_: self.app_ref.go_to("auth"),
                )
            )

    def _logout(self) -> None:
        self.app_ref.client.clear_session()
        self._refresh_header_and_actions()

    def load_therapists(self) -> None:
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Fetching therapists..."
        query = self.search_input.text.strip()
        run_async(
            lambda: self.app_ref.client.list_therapists(query=query),
            self._render_therapists,
            self._on_error,
        )

    def _render_therapists(self, therapists: list[dict[str, Any]]) -> None:
        self.list_box.clear_widgets()
        if not therapists:
            self.status_lbl.text = "No therapists available yet. Register as a Therapist!"
            return
        self.status_lbl.text = f"{len(therapists)} Psychologists & Therapists Online • ₹100/Session"

        for therapist in therapists:
            card = CardBox()
            card.add_widget(
                make_label(
                    f"{therapist['full_name']}  •  ₹{therapist['session_price_inr']}",
                    bold=True,
                    font_size=17,
                    color=PRIMARY_COLOR,
                )
            )
            card.add_widget(
                make_label(
                    f"{therapist['title']} ({therapist['experience_years']} yrs exp)",
                    bold=True,
                    font_size=14,
                    color=MUTED_COLOR,
                )
            )
            card.add_widget(make_label(f"Specialization: {therapist['specialization']}", font_size=14))
            card.add_widget(make_label(f"Languages: {therapist['languages']}", font_size=13, color=MUTED_COLOR))
            if therapist.get("bio"):
                card.add_widget(make_label(therapist["bio"], font_size=13))

            card.add_widget(
                make_button(
                    f"Book Session (₹{therapist['session_price_inr']})",
                    lambda _btn, t=therapist: self._open_booking(t),
                    height=42,
                )
            )
            self.list_box.add_widget(card)

    def _open_booking(self, therapist: dict[str, Any]) -> None:
        if not self.app_ref.client.is_authenticated:
            self.app_ref.go_to("auth")
            return
        self.app_ref.selected_therapist = therapist
        self.app_ref.go_to("booking")

    def _on_error(self, exc: Exception) -> None:
        self.status_lbl.color = ERROR_COLOR
        self.status_lbl.text = str(exc)
