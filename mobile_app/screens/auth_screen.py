"""Authentication screen: Login and Signup for Therapists and Clients."""

from __future__ import annotations

from typing import Any

from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner

from .styles import (
    ERROR_COLOR,
    MUTED_COLOR,
    PRIMARY_COLOR,
    SUCCESS_COLOR,
    CardBox,
    build_header,
    make_button,
    make_input,
    make_label,
    run_async,
)


class AuthScreen(Screen):
    """Allows Psychologists/Therapists and Clients to log in or create accounts."""

    def __init__(self, app_ref: Any, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self._is_register = False

        root = BoxLayout(orientation="vertical")
        root.add_widget(
            build_header(
                "MindCare ₹100 • Login / Signup",
                left_text="Back",
                on_left=lambda *_: self.app_ref.go_to("home"),
            )
        )

        scroll = ScrollView()
        container = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(16),
            spacing=dp(12),
        )
        container.bind(minimum_height=container.setter("height"))

        self.status_lbl = make_label("", font_size=14, color=ERROR_COLOR)
        container.add_widget(self.status_lbl)

        # Server configuration card
        srv_card = CardBox()
        srv_card.add_widget(make_label("Backend Server URL (Online API)", bold=True, font_size=14))
        self.server_input = make_input("https://your-app.onrender.com", text=self.app_ref.client.base_url)
        srv_card.add_widget(self.server_input)
        srv_card.add_widget(make_button("Save Server URL", self._save_server, bg=MUTED_COLOR, height=38))
        container.add_widget(srv_card)

        # Main Auth card
        self.card = CardBox()
        self.mode_btn = make_button("Switch to Create New Account", self._toggle_mode, bg=MUTED_COLOR, height=40)
        self.card.add_widget(self.mode_btn)

        self.role_spinner = Spinner(
            text="therapist (₹100/Session Account)",
            values=("therapist (₹100/Session Account)", "client (Book ₹100 Session)"),
            size_hint_y=None,
            height=dp(44),
        )
        self.role_spinner.bind(text=lambda *_: self._refresh_fields())

        self.name_input = make_input("Full Name (e.g. Dr. Priya Verma)")
        self.phone_input = make_input("Phone (Optional)")
        self.email_input = make_input("Email")
        self.pass_input = make_input("Password (min 6 chars)", password=True)

        # Therapist-specific registration inputs
        self.title_input = make_input("Title (e.g. Clinical Psychologist)", text="Psychologist & Therapist")
        self.spec_input = make_input(
            "Specialization (e.g. Anxiety, Stress, Depression)",
            text="Anxiety, Stress, Depression & Counseling",
        )
        self.qual_input = make_input("Qualification", text="M.Phil Psychology")
        self.exp_input = make_input("Experience Years", text="2")
        self.lang_input = make_input("Languages", text="Hindi, English")

        self.submit_btn = make_button("Login", self._submit, bg=PRIMARY_COLOR, height=46)
        container.add_widget(self.card)

        scroll.add_widget(container)
        root.add_widget(scroll)
        self.add_widget(root)
        self._refresh_fields()

    def on_pre_enter(self, *_args: Any) -> None:
        self.server_input.text = self.app_ref.client.base_url
        self.status_lbl.text = ""

    def _toggle_mode(self, *_args: Any) -> None:
        self._is_register = not self._is_register
        self._refresh_fields()

    def _refresh_fields(self) -> None:
        for widget in list(self.card.children):
            if widget is not self.mode_btn:
                self.card.remove_widget(widget)

        if self._is_register:
            self.mode_btn.text = "Already have an account? Switch to Login"
            self.card.add_widget(make_label("Account Type", bold=True, font_size=14))
            self.card.add_widget(self.role_spinner)
            self.card.add_widget(self.name_input)
            self.card.add_widget(self.phone_input)
            self.card.add_widget(self.email_input)
            self.card.add_widget(self.pass_input)
            if self.role_spinner.text.startswith("therapist"):
                self.card.add_widget(make_label("Therapist Details (Session Fixed at ₹100)", bold=True, font_size=14))
                self.card.add_widget(self.title_input)
                self.card.add_widget(self.spec_input)
                self.card.add_widget(self.qual_input)
                self.card.add_widget(self.exp_input)
                self.card.add_widget(self.lang_input)
            self.submit_btn.text = "Create Account"
        else:
            self.mode_btn.text = "New Therapist or Client? Create Account"
            self.card.add_widget(self.email_input)
            self.card.add_widget(self.pass_input)
            self.submit_btn.text = "Login"

        self.card.add_widget(self.submit_btn)

    def _save_server(self, *_args: Any) -> None:
        try:
            self.app_ref.client.set_base_url(self.server_input.text)
            self.status_lbl.color = SUCCESS_COLOR
            self.status_lbl.text = f"Saved server: {self.app_ref.client.base_url}"
        except ValueError as exc:
            self.status_lbl.color = ERROR_COLOR
            self.status_lbl.text = str(exc)

    def _submit(self, *_args: Any) -> None:
        self.status_lbl.color = MUTED_COLOR
        self.status_lbl.text = "Connecting..."
        self.submit_btn.disabled = True

        email = self.email_input.text.strip()
        password = self.pass_input.text

        if not self._is_register:
            def _login():
                return self.app_ref.client.login(email, password)

            run_async(_login, self._on_auth_ok, self._on_auth_err)
            return

        role = "therapist" if self.role_spinner.text.startswith("therapist") else "client"
        try:
            exp_years = int(self.exp_input.text.strip() or "1")
        except ValueError:
            exp_years = 1

        payload: dict[str, Any] = {
            "role": role,
            "full_name": self.name_input.text.strip(),
            "phone": self.phone_input.text.strip(),
            "email": email,
            "password": password,
        }
        if role == "therapist":
            payload.update(
                {
                    "title": self.title_input.text.strip(),
                    "specialization": self.spec_input.text.strip(),
                    "qualification": self.qual_input.text.strip(),
                    "experience_years": max(0, exp_years),
                    "languages": self.lang_input.text.strip(),
                }
            )

        run_async(
            lambda: self.app_ref.client.register(payload),
            self._on_auth_ok,
            self._on_auth_err,
        )

    def _on_auth_ok(self, data: dict[str, Any]) -> None:
        self.submit_btn.disabled = False
        user = data.get("user", {})
        target = "therapist_dashboard" if user.get("role") == "therapist" else "home"
        self.app_ref.go_to(target)

    def _on_auth_err(self, exc: Exception) -> None:
        self.submit_btn.disabled = False
        self.status_lbl.color = ERROR_COLOR
        self.status_lbl.text = str(exc)
