"""Shared password field for customer and shop account forms."""
import reflex as rx

from state.auth_state import AuthState


def password_input(register=False, show_key=False):
    slots = [rx.input.slot(rx.icon("key_round", size=17))] if show_key else []
    slots.append(rx.input.slot(
        rx.button(
            rx.cond(AuthState.password_visible, rx.icon("eye_off", size=18), rx.icon("eye", size=18)),
            type="button",
            on_click=AuthState.toggle_password_visibility,
            aria_label=rx.cond(AuthState.password_visible, "Hide password", "Show password"),
            aria_pressed=AuthState.password_visible,
            title=rx.cond(AuthState.password_visible, "Hide password", "Show password"),
            variant="ghost", color_scheme="gray", size="2",
            cursor="pointer", margin="0", padding="6px",
        ),
        side="right",
    ))
    return rx.input(
        *slots, name="password",
        type=rx.cond(AuthState.password_visible, "text", "password"),
        placeholder="At least 8 characters" if register else "Enter your password",
        required=True, min_length=8 if register else 1, max_length=72,
        auto_complete="new-password" if register else "current-password", size="3",
    )
