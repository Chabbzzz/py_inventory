"""Shared sign-out confirmation for customer and shop navigation."""
import reflex as rx

from state.auth_state import AuthState


def logout_dialog():
    return rx.alert_dialog.root(
        rx.alert_dialog.content(
            rx.alert_dialog.title("Sign out?"),
            rx.alert_dialog.description("You can sign in again whenever you're ready."),
            rx.box(
                rx.alert_dialog.cancel(rx.button("Stay signed in", variant="soft", color_scheme="gray")),
                rx.alert_dialog.action(rx.button("Sign out", color_scheme="red", on_click=AuthState.logout)),
                class_name="dialog-actions",
            ),
        ),
        open=AuthState.logout_confirmation_open,
        on_open_change=AuthState.set_logout_confirmation,
    )
