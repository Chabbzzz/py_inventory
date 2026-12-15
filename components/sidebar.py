"""Responsive navigation for the shop workspace."""
import reflex as rx
from components.navbar import brand
from state.auth_state import AuthState


def sidebar(active="dashboard"):
    def link(label, icon, href, key):
        return rx.link(rx.icon(icon, size=19), label, href=href,
                       class_name="sidebar-link active" if active == key else "sidebar-link")
    return rx.el.aside(
        brand("/admin/dashboard"), rx.text(AuthState.store_name, class_name="sidebar-label"),
        rx.el.nav(link("Overview", "layout_dashboard", "/admin/dashboard", "dashboard"),
                  link("Inventory", "smartphone", "/admin/inventory", "inventory"),
                  link("Orders & sales", "package", "/admin/orders", "orders"), class_name="sidebar-links"),
        rx.box(rx.box(rx.icon("user_round", size=19), class_name="avatar"),
               rx.box(rx.text(AuthState.full_name, weight="medium"), rx.text("Shop administrator", class_name="sidebar-role")),
               rx.button(rx.icon("log_out", size=17), on_click=AuthState.request_logout_confirmation, aria_label="Sign out", variant="ghost", color_scheme="gray"),
               class_name="sidebar-account"),
        class_name="admin-sidebar",
    )
