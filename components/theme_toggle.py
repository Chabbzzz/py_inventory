"""Shared browser-persisted light/dark mode control."""

import reflex as rx
from reflex.style import toggle_color_mode


def theme_toggle():
    label = rx.color_mode_cond("Switch to dark mode", "Switch to light mode")
    return rx.button(
        rx.color_mode_cond(rx.icon("moon", size=18), rx.icon("sun", size=18)),
        on_click=toggle_color_mode,
        aria_label=label,
        title=label,
        variant="ghost",
        class_name="theme-toggle",
    )
