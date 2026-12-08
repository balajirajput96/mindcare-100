"""Shared Kivy theme colors, responsive widgets, and async execution helpers."""

from __future__ import annotations

import threading
from typing import Any, Callable

from kivy.clock import Clock
from kivy.graphics import Color, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput

BG_COLOR = (0.957, 0.973, 0.969, 1)
SURFACE_COLOR = (1, 1, 1, 1)
PRIMARY_COLOR = (0.059, 0.463, 0.431, 1)
PRIMARY_DARK = (0.067, 0.369, 0.349, 1)
ACCENT_COLOR = (0.961, 0.620, 0.043, 1)
TEXT_COLOR = (0.075, 0.165, 0.153, 1)
MUTED_COLOR = (0.333, 0.420, 0.408, 1)
ERROR_COLOR = (0.725, 0.110, 0.110, 1)
SUCCESS_COLOR = (0.082, 0.502, 0.239, 1)


def run_async(
    work: Callable[[], Any],
    on_success: Callable[[Any], None],
    on_error: Callable[[Exception], None],
) -> None:
    """Execute blocking network work in a daemon thread and dispatch callbacks on Kivy main thread."""

    def _worker() -> None:
        try:
            result = work()
        except Exception as exc:
            Clock.schedule_once(lambda _dt: on_error(exc), 0)
            return
        Clock.schedule_once(lambda _dt: on_success(result), 0)

    threading.Thread(target=_worker, daemon=True).start()


def make_label(
    text: str,
    *,
    font_size: int = 15,
    bold: bool = False,
    color: tuple[float, float, float, float] = TEXT_COLOR,
    height: int | None = None,
) -> Label:
    """Create a left-aligned auto-wrapping Label suitable for ScrollViews."""
    lbl = Label(
        text=text,
        font_size=dp(font_size),
        bold=bold,
        color=color,
        halign="left",
        valign="top",
        size_hint_y=None,
    )
    if height is not None:
        lbl.height = dp(height)
        lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (max(w, 100), dp(height))))
    else:
        lbl.bind(
            width=lambda inst, w: setattr(inst, "text_size", (max(w, 100), None)),
            texture_size=lambda inst, ts: setattr(inst, "height", ts[1] + dp(4)),
        )
    return lbl


def make_button(
    text: str,
    on_press: Callable[[Any], None],
    *,
    bg: tuple[float, float, float, float] = PRIMARY_COLOR,
    fg: tuple[float, float, float, float] = (1, 1, 1, 1),
    height: int = 44,
) -> Button:
    """Create a flat modern button."""
    btn = Button(
        text=text,
        size_hint_y=None,
        height=dp(height),
        background_normal="",
        background_color=bg,
        color=fg,
        bold=True,
        font_size=dp(15),
    )
    btn.bind(on_press=on_press)
    return btn


def make_input(
    hint: str,
    *,
    text: str = "",
    password: bool = False,
    multiline: bool = False,
    height: int = 44,
) -> TextInput:
    """Create a styled TextInput field."""
    return TextInput(
        text=text,
        hint_text=hint,
        password=password,
        multiline=multiline,
        size_hint_y=None,
        height=dp(height),
        padding=[dp(10), dp(10), dp(10), dp(10)],
        background_normal="",
        background_color=(0.98, 0.99, 0.99, 1),
        foreground_color=TEXT_COLOR,
        font_size=dp(15),
    )


class CardBox(BoxLayout):
    """Rounded white card container that auto-sizes vertically."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(
            orientation="vertical",
            size_hint_y=None,
            padding=dp(14),
            spacing=dp(8),
            **kwargs,
        )
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            Color(*SURFACE_COLOR)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(12)])
        self.bind(pos=self._sync_bg, size=self._sync_bg)

    def _sync_bg(self, *_args: Any) -> None:
        self._rect.pos = self.pos
        self._rect.size = self.size


def build_header(
    title: str,
    *,
    left_text: str | None = None,
    on_left: Callable[[Any], None] | None = None,
    right_text: str | None = None,
    on_right: Callable[[Any], None] | None = None,
) -> BoxLayout:
    """Build a consistent top navigation bar."""
    bar = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(56),
        padding=[dp(12), dp(8)],
        spacing=dp(8),
    )
    with bar.canvas.before:
        Color(*PRIMARY_DARK)
        rect = RoundedRectangle(pos=bar.pos, size=bar.size, radius=[0])
    bar.bind(
        pos=lambda inst, p: setattr(rect, "pos", p),
        size=lambda inst, s: setattr(rect, "size", s),
    )

    if left_text and on_left:
        btn_left = make_button(left_text, on_left, bg=PRIMARY_COLOR, height=40)
        btn_left.size_hint_x = 0.28
        bar.add_widget(btn_left)

    lbl = Label(
        text=title,
        bold=True,
        font_size=dp(17),
        color=(1, 1, 1, 1),
        halign="center",
        valign="middle",
    )
    bar.add_widget(lbl)

    if right_text and on_right:
        btn_right = make_button(right_text, on_right, bg=ACCENT_COLOR, fg=TEXT_COLOR, height=40)
        btn_right.size_hint_x = 0.32
        bar.add_widget(btn_right)

    return bar
