"""Reflex application entrypoint and route registration."""

import reflex as rx

from pages.admin import admin_orders_page, dashboard_page, inventory_page
from pages.auth import login_page, register_page, shop_login_page, shop_register_page
from pages.storefront import cart_page, favorites_page, orders_page, profile_page, storefront
from state.auth_state import AuthState
from state.customer_state import CustomerState
from state.shop_state import ShopState
from services.health import health_api

app = rx.App(api_transformer=health_api, stylesheets=["/styles.css", "/customer.css", "/shop-auth.css", "/branding.css", "/refinement.css", "/dark-mode.css", "/checkout.css", "/carousel.css"])

app.add_page(login_page, route="/login", title="Customer sign in · Nova Mobile", on_load=AuthState.clear_auth_message)
app.add_page(register_page, route="/register", title="Create customer account · Nova Mobile", on_load=AuthState.clear_auth_message)
app.add_page(shop_login_page, route="/admin/login", title="Shop sign in · Nova Mobile", on_load=AuthState.clear_auth_message)
app.add_page(shop_register_page, route="/admin/register", title="Create shop account · Nova Mobile", on_load=AuthState.clear_auth_message)
app.add_page(storefront, route="/", title="Nova Mobile · Phone Store", on_load=[CustomerState.reset_hero_carousel, CustomerState.poll_catalog])
app.add_page(storefront, route="/shop", title="Shop phones · Nova Mobile", on_load=[CustomerState.reset_hero_carousel, CustomerState.poll_catalog])
app.add_page(favorites_page, route="/favorites", title="Favorites · Nova Mobile", on_load=[AuthState.require_customer, CustomerState.poll_favorites])
app.add_page(cart_page, route="/cart", title="Your cart · Nova Mobile", on_load=[AuthState.require_customer, CustomerState.poll_cart])
app.add_page(orders_page, route="/my-orders", title="My orders · Nova Mobile", on_load=[AuthState.require_customer, CustomerState.poll_orders])
app.add_page(profile_page, route="/profile", title="My profile · Nova Mobile", on_load=[AuthState.require_customer, CustomerState.load_profile])
app.add_page(dashboard_page, route="/admin/dashboard", title="Dashboard · Nova Mobile Admin", on_load=[AuthState.require_shop, ShopState.watch_shop_updates])
app.add_page(inventory_page, route="/admin/inventory", title="Inventory · Nova Mobile Admin", on_load=[AuthState.require_shop, ShopState.watch_shop_updates])
app.add_page(admin_orders_page, route="/admin/orders", title="Orders · Nova Mobile Admin", on_load=[AuthState.require_shop, ShopState.watch_shop_updates])
