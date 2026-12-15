"""Dedicated account forms for the store workspace."""
import os
import reflex as rx

from components.common import field
from components.password_input import password_input
from components.navbar import brand
from components.theme_toggle import theme_toggle
from state.auth_state import AuthState


def shop_auth_page(register=False):
    registration_enabled = os.getenv("SHOP_REGISTRATION_ENABLED", "false").lower() in {"1", "true", "yes"}
    identity_fields = []
    if register:
        identity_fields.append(field("Administrator name", rx.input(
            name="full_name", placeholder="Your full name", required=True,
            max_length=100, auto_complete="name", size="3")))
        identity_fields.append(field("Store name", rx.input(
            name="store_name", placeholder="Your store's name", required=True,
            max_length=100, auto_complete="organization", size="3")))
    identity_fields.append(field("Email address", rx.input(
        rx.input.slot(rx.icon("mail", size=17)), name="email", type="email",
        placeholder="you@yourstore.com", required=True, max_length=120,
        auto_complete="email", size="3")))
    if register:
        identity_fields.append(field("Contact number", rx.input(
            name="phone", type="tel", placeholder="09XX XXX XXXX", max_length=20,
            auto_complete="tel", size="3")))

    password = field("Create password" if register else "Password",
                     password_input(register=register, show_key=True))

    if register:
        form_fields = rx.fragment(
            rx.box(rx.text("01", class_name="shop-form-step"), rx.heading("Account details", size="3"), class_name="shop-form-section"),
            rx.box(*identity_fields, password, class_name="shop-auth-field-grid"),
            rx.box(rx.text("02", class_name="shop-form-step"), rx.heading("Store contact", size="3"), class_name="shop-form-section"),
            field("Store address", rx.text_area(name="address", placeholder="Street, barangay, city, postal code", rows="3")),
            rx.text("Your store starts with an empty inventory. Add your own listings after registration.", class_name="helper-text"),
        )
    else:
        form_fields = rx.fragment(*identity_fields, password)

    return rx.box(
        rx.el.header(
            rx.box(brand("/admin/login"),
                   rx.box(rx.box(rx.icon("store", size=15), rx.text("SHOP PORTAL"), class_name="shop-auth-header-label"), theme_toggle(), class_name="shop-auth-header-actions"),
                   class_name="shop-auth-header-inner"),
            class_name="shop-auth-header",
        ),
        rx.el.main(
            rx.box(
                rx.link(rx.icon("arrow_left", size=15), "Back to sign in", href="/admin/login", class_name="back-link") if register else rx.fragment(),
                rx.box(
                    rx.el.aside(
                        rx.box(rx.image(src="/nova-mobile-logo.png", alt="Nova Mobile", class_name="shop-auth-logo"), class_name="shop-auth-logo-panel"),
                        rx.text("STORE ADMINISTRATION", class_name="eyebrow"),
                        rx.heading("Manage your store.", class_name="shop-auth-headline"),
                        rx.text("Add phones, update stock, and manage orders.", class_name="shop-auth-intro"),
                        class_name="shop-auth-overview",
                    ),
                    rx.box(
                        rx.el.nav(
                            rx.link("Sign in", href="/admin/login", class_name="shop-auth-tab" + (" active" if not register else ""),
                                    aria_current="page" if not register else "false"),
                            (rx.link("Create account", href="/admin/register", class_name="shop-auth-tab" + (" active" if register else ""),
                                    aria_current="page" if register else "false") if registration_enabled else rx.fragment()),
                            class_name="shop-auth-tabs", aria_label="Shop account pages",
                        ),
                        rx.box(
                            rx.text("GET YOUR WORKSPACE READY" if register else "WELCOME TO YOUR WORKSPACE", class_name="eyebrow"),
                            rx.heading("Create a shop account" if register else "Sign in to your store", class_name="shop-auth-title"),
                            rx.text("Set up your administrator account to get started." if register else "Enter your account details to open the dashboard.", class_name="muted"),
                            rx.cond(AuthState.message != "", rx.callout(AuthState.message, icon="info", color_scheme="red", role="alert", margin_top="20px")),
                            (rx.form(
                                form_fields,
                                rx.button("Create shop account" if register else "Open dashboard", rx.icon("arrow_right", size=18),
                                          type="submit", size="3", width="100%"),
                                on_submit=AuthState.shop_register if register else AuthState.shop_login,
                                class_name="shop-account-form",
                            ) if not register or registration_enabled else rx.callout("Shop registration is closed. Ask the store owner for access.", icon="info")),
                            (rx.text("Already registered? " if register else "New to the workspace? ",
                                    rx.link("Sign in to your shop" if register else "Create a shop account", href="/admin/login" if register else "/admin/register"),
                                    class_name="shop-auth-switch") if registration_enabled or register else rx.fragment()),
                            class_name="shop-auth-form-body",
                        ),
                        class_name="shop-auth-form-panel",
                    ),
                    class_name="shop-auth-card page-enter",
                ),
                rx.box(rx.text("Nova Mobile · Store management"),
                       rx.link("Looking for the customer sign in?", rx.icon("arrow_up_right", size=14), href="/login"),
                       class_name="shop-auth-footer"),
                class_name="shop-auth-container registration" if register else "shop-auth-container",
            ),
            class_name="shop-auth-main",
        ),
        class_name="shop-auth-page",
    )
