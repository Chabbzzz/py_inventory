"""Account pages with visible labels and a responsive split layout."""
import reflex as rx
from components.common import field
from components.password_input import password_input
from components.navbar import brand
from components.theme_toggle import theme_toggle
from state.auth_state import AuthState
from pages.shop_auth import shop_auth_page


def auth_page(register=False, shop=False):
    login_url = "/admin/login" if shop else "/login"
    register_url = "/admin/register" if shop else "/register"
    login_handler = AuthState.shop_login if shop else AuthState.login
    register_handler = AuthState.shop_register if shop else AuthState.register
    controls = []
    if register:
        controls.append(field("Full name", rx.input(name="full_name", placeholder="Your full name", required=True, max_length=100, auto_complete="name", size="3")))
    controls.append(field("Email address", rx.input(name="email", type="email", placeholder="you@example.com", required=True, max_length=120, auto_complete="email", size="3")))
    if register:
        controls.extend([
            field("Phone number", rx.input(name="phone", type="tel", placeholder="09XX XXX XXXX", max_length=20, auto_complete="tel", size="3")),
            field("Store address" if shop else "Delivery address", rx.text_area(name="address", placeholder="Street, barangay, city", rows="2")),
        ])
    controls.append(field("Password", password_input(register=register)))
    return rx.box(
        rx.el.aside(brand(), rx.box(rx.text("CUSTOMER ACCOUNT", class_name="eyebrow"),
                                  rx.heading("Shop phones online.", class_name="auth-headline"),
                                  rx.text("Save favorites, check out, and track your orders in one place.", class_name="auth-description")),
                    class_name="auth-aside"),
        rx.el.main(rx.box(rx.link(rx.icon("arrow_left", size=16), "Back to sign in", href=login_url, class_name="back-link") if register else rx.fragment(),
                          theme_toggle(), class_name="auth-top-controls"),
                   rx.box(rx.text("SHOP ACCOUNT" if shop else "CUSTOMER ACCOUNT", class_name="eyebrow"),
                          rx.heading(("Create a shop account" if register else "Shop sign in") if shop else ("Create your account" if register else "Welcome back"), class_name="page-title"),
                          rx.text(("Create an account to manage your own inventory and orders." if register else "Sign in with your shop administrator account.") if shop else ("Create an account to save phones and track orders." if register else "Sign in to your customer account."), class_name="muted"),
                          rx.cond(AuthState.message != "", rx.callout(AuthState.message, icon="info", color_scheme="red", role="alert")),
                          rx.form(*controls, rx.button(("Create shop account" if shop else "Create account") if register else "Sign in", rx.icon("arrow_right", size=17), type="submit", size="3", width="100%"),
                                  on_submit=register_handler if register else login_handler, class_name="stack-form"),
                          rx.text("Already have an account? " if register else "Need an account? ",
                                  rx.link("Sign in" if register else "Create an account", href=login_url if register else register_url), class_name="auth-switch"),
                          rx.text("Shopping for a phone? " if shop else "Managing the store? ",
                                  rx.link("Customer sign in" if shop else "Shop sign in", href="/login" if shop else "/admin/login"), class_name="auth-switch"),
                          class_name="auth-card page-enter"), class_name="auth-main"),
        class_name="auth-layout",
    )


def login_page():
    return auth_page()


def register_page():
    return auth_page(register=True)


def shop_login_page():
    return shop_auth_page()


def shop_register_page():
    return shop_auth_page(register=True)
