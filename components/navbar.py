"""Customer navigation shared by all storefront pages."""
import reflex as rx
from components.logout_dialog import logout_dialog
from components.theme_toggle import theme_toggle
from state.auth_state import AuthState
from state.customer_state import CustomerState


def brand(href="/shop"):
    return rx.link(
        rx.image(src="/nova-mobile-logo.png", alt="Nova Mobile", class_name="brand-logo"),
        href=href, class_name="brand", aria_label="Nova Mobile home",
    )


def navbar(active="shop"):
    def nav(label, icon, href, key):
        return rx.link(
            rx.icon(icon, size=17), rx.text(label),
            rx.cond(CustomerState.cart_count > 0, rx.badge(CustomerState.cart_count, radius="full")) if key == "cart" else rx.fragment(),
            href=href, class_name="nav-link active" if active == key else "nav-link",
            aria_current="page" if active == key else "false",
        )
    return rx.el.header(
        rx.box(
            brand(),
            rx.el.nav(nav("Shop phones", "store", "/shop", "shop"), nav("Wishlist", "heart", "/favorites", "favorites"),
                      nav("Cart", "shopping_bag", "/cart", "cart"), nav("My orders", "package", "/my-orders", "orders"),
                      class_name="customer-links", aria_label="Store navigation"),
            rx.box(theme_toggle(), rx.cond(
                AuthState.logged_in,
                rx.dropdown_menu.root(
                    rx.dropdown_menu.trigger(rx.button(
                        rx.box(rx.icon("user_round", size=17), class_name="account-avatar"),
                        rx.text("My account"), rx.icon("chevron_down", size=14),
                        variant="ghost", class_name="account-trigger", aria_label="Account menu")),
                    rx.dropdown_menu.content(
                        rx.text(AuthState.full_name, size="2", weight="medium", padding="8px 12px", max_width="240px", overflow_wrap="anywhere"),
                        rx.dropdown_menu.separator(),
                        rx.cond(AuthState.role == "shop",
                            rx.dropdown_menu.item("Shop dashboard", on_select=rx.redirect("/admin/dashboard")),
                            rx.dropdown_menu.item("My profile", on_select=rx.redirect("/profile"))),
                        rx.cond(AuthState.role == "customer", rx.dropdown_menu.item("My orders", on_select=rx.redirect("/my-orders"))),
                        rx.dropdown_menu.separator(),
                        rx.dropdown_menu.item("Sign out", on_select=AuthState.request_logout_confirmation, color="red"),
                        align="end", min_width="210px")),
                rx.hstack(rx.link("Sign in", href="/login", class_name="signin-link"),
                          rx.link("Join us", href="/register", class_name="primary-link"), align="center", spacing="4"),
            ), class_name="nav-account"),
            class_name="navbar-inner",
        ), logout_dialog(), class_name="store-navbar",
    )


