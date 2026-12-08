"""Main Kivy Android entry point for MindCare ₹100."""

from __future__ import annotations

from typing import Any

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.screenmanager import ScreenManager

try:
    from .api_client import MindCareClient
    from .config import APP_NAME
    from .screens.auth_screen import AuthScreen
    from .screens.booking_screen import BookingScreen
    from .screens.home_screen import HomeScreen
    from .screens.sessions_screen import SessionsScreen
    from .screens.styles import BG_COLOR
    from .screens.therapist_dashboard import TherapistDashboardScreen
except ImportError:
    from api_client import MindCareClient
    from config import APP_NAME
    from screens.auth_screen import AuthScreen
    from screens.booking_screen import BookingScreen
    from screens.home_screen import HomeScreen
    from screens.sessions_screen import SessionsScreen
    from screens.styles import BG_COLOR
    from screens.therapist_dashboard import TherapistDashboardScreen


class MindCareApp(App):
    """Kivy Mobile Application connecting Psychologists, Therapists, and Clients at ₹100."""

    title = APP_NAME

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.client = MindCareClient()
        self.selected_therapist: dict[str, Any] | None = None
        self.sm = ScreenManager()

    def build(self) -> ScreenManager:
        Window.clearcolor = BG_COLOR
        self.sm.add_widget(HomeScreen(self, name="home"))
        self.sm.add_widget(AuthScreen(self, name="auth"))
        self.sm.add_widget(BookingScreen(self, name="booking"))
        self.sm.add_widget(SessionsScreen(self, name="sessions"))
        self.sm.add_widget(TherapistDashboardScreen(self, name="therapist_dashboard"))
        self.sm.current = "therapist_dashboard" if self.client.is_therapist else "home"
        return self.sm

    def go_to(self, screen_name: str) -> None:
        self.sm.current = screen_name


if __name__ == "__main__":
    MindCareApp().run()
