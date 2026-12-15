"""Customer storefront, favorites, cart, and order checkout events."""

import asyncio
from time import monotonic
from datetime import datetime
from decimal import Decimal
from uuid import uuid4
import logging

import reflex as rx
from reflex_components_sonner.toast import ToastAction
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from db import SessionLocal
from models import CartItem, Favorite, Order, OrderItem, Phone, User
from services.shop_updates import publish_shop_update
from state.auth_state import AuthState
from state.view_types import PhoneRow, CartRow, CustomerOrderRow


logger = logging.getLogger(__name__)


def _phone_dict(phone: Phone, favorite_ids: set[int] | None = None) -> dict:
    return {"id": phone.id, "shop_id": phone.shop_id, "store_name": phone.shop.store_name, "brand": phone.brand, "model": phone.model, "specs": phone.specs or "", "condition": phone.condition,
            "price": float(phone.price), "price_label": f"₱{phone.price:,.2f}", "stock": phone.stock,
            "description": phone.description or "", "image_url": phone.image_url or "", "favorite": phone.id in (favorite_ids or set())}


def _read_catalog(user_id: int) -> list[PhoneRow]:
    with SessionLocal() as session:
        phones = session.scalars(select(Phone).options(selectinload(Phone.shop))
                                 .where(Phone.is_active.is_(True)).order_by(Phone.created_at.desc())).all()
        favorite_ids = set(session.scalars(select(Favorite.phone_id).where(Favorite.user_id == user_id)).all()) if user_id else set()
        return [_phone_dict(phone, favorite_ids) for phone in phones]


def _read_favorites(user_id: int) -> list[PhoneRow]:
    with SessionLocal() as session:
        phones = session.scalars(select(Phone).options(selectinload(Phone.shop))
                                 .join(Favorite, Favorite.phone_id == Phone.id)
                                 .where(Favorite.user_id == user_id, Phone.is_active.is_(True))).all()
        return [_phone_dict(phone, {phone.id}) for phone in phones]


def _read_cart(user_id: int) -> list[CartRow]:
    if not user_id:
        return []
    with SessionLocal() as session:
        rows = session.execute(select(CartItem, Phone).join(Phone, CartItem.phone_id == Phone.id)
                               .options(selectinload(Phone.shop))
                               .where(CartItem.user_id == user_id, Phone.is_active.is_(True))).all()
        return [{**_phone_dict(phone), "selected": True, "quantity": item.quantity,
                 "line_total": float(phone.price * item.quantity),
                 "line_total_label": f"₱{phone.price * item.quantity:,.2f}"} for item, phone in rows]


def _read_orders(user_id: int) -> list[CustomerOrderRow]:
    with SessionLocal() as session:
        orders = session.scalars(select(Order).options(
            selectinload(Order.shop), selectinload(Order.items).selectinload(OrderItem.phone))
            .where(Order.user_id == user_id).order_by(Order.created_at.desc())).all()
        return [{"id": order.id, "store_name": order.shop.store_name, "order_number": order.order_number,
                 "total": f"₱{order.total_amount:,.2f}", "status": order.status,
                 "date": order.created_at.strftime("%b %d, %Y") if order.created_at else "",
                 "recipient": order.recipient_name, "payment_method": order.payment_method,
                 "payment_ref": order.payment_ref or "—",
                 "items": [f"{item.phone.brand} {item.phone.model} × {item.quantity} @ ₱{item.unit_price:,.2f}" for item in order.items]}
                for order in orders]


class CustomerState(AuthState):
    catalog: list[PhoneRow] = []
    favorites: list[PhoneRow] = []
    cart: list[CartRow] = []
    cart_owner_id: int = 0
    search_text: str = ""
    brand_filter: str = "All"
    sort_order: str = "Recommended"
    hero_index: int = 0
    hero_paused: bool = False
    hero_manual_until: float = 0.0
    hero_last_tick: float = 0.0
    checkout_address: str = ""
    checkout_contact: str = ""
    payment_method: str = "Cash on Delivery"
    notice: str = ""
    orders: list[CustomerOrderRow] = []
    receipt_number: str = ""
    receipt_open: bool = False
    checkout_open: bool = False
    checkout_phone_id: int = 0
    checkout_product: str = ""
    checkout_price: str = ""
    checkout_store_name: str = ""
    checkout_error: str = ""
    profile_name: str = ""
    profile_email: str = ""
    profile_phone: str = ""
    profile_address: str = ""
    profile_message: str = ""
    profile_error: bool = False

    @rx.var
    def cart_subtotal(self) -> float:
        return round(sum(row["price"] * row["quantity"] for row in self.cart if row["selected"]), 2)

    @rx.var
    def cart_count(self) -> int:
        return sum(row["quantity"] for row in self.cart)

    @rx.var
    def selected_cart_count(self) -> int:
        return sum(row["quantity"] for row in self.cart if row["selected"])

    @rx.var
    def selected_cart_lines(self) -> int:
        return sum(1 for row in self.cart if row["selected"])

    @rx.var
    def all_cart_selected(self) -> bool:
        return bool(self.cart) and all(row["selected"] for row in self.cart)

    @rx.var
    def subtotal_label(self) -> str:
        return f"₱{self.cart_subtotal:,.2f}"

    @rx.var
    def brands(self) -> list[str]:
        return ["All"] + sorted({p["brand"] for p in self.catalog})

    @rx.var
    def visible_phones(self) -> list[PhoneRow]:
        rows = self.catalog
        query = self.search_text.strip().lower()
        if query:
            rows = [p for p in rows if query in p["brand"].lower() or query in p["model"].lower()]
        if self.brand_filter != "All":
            rows = [p for p in rows if p["brand"] == self.brand_filter]
        if self.sort_order == "Price: low to high":
            rows = sorted(rows, key=lambda p: p["price"])
        elif self.sort_order == "Price: high to low":
            rows = sorted(rows, key=lambda p: p["price"], reverse=True)
        return rows

    @rx.event
    def load_catalog(self):
        self._apply_catalog(_read_catalog(self.user_id))
        return self.load_cart()

    def _apply_catalog(self, catalog: list[PhoneRow]):
        self.catalog = catalog
        if self.checkout_open and self.checkout_phone_id:
            phone = next((p for p in catalog if p["id"] == self.checkout_phone_id), None)
            if phone is None:
                self.checkout_error = "This phone is no longer available. Close checkout and choose another."
            else:
                self.checkout_product = f'{phone["brand"]} {phone["model"]}'
                self.checkout_price = phone["price_label"]
                self.checkout_store_name = phone["store_name"]
                if phone["stock"] < 1:
                    self.checkout_error = "This phone is out of stock. Close checkout and choose another."
                elif self.checkout_error.startswith(("This phone is no longer available", "This phone is out of stock")):
                    self.checkout_error = ""

    @rx.event
    async def poll_catalog(self):
        user_id = self.user_id
        catalog, cart = await asyncio.gather(
            asyncio.to_thread(_read_catalog, user_id), asyncio.to_thread(_read_cart, user_id))
        if self.user_id != user_id:
            return
        self._apply_catalog(catalog)
        self._apply_cart(cart)

    @rx.event
    def set_search(self, value: str):
        self.search_text = value

    @rx.event
    def set_brand(self, value: str):
        self.brand_filter = value

    @rx.event
    def set_sort(self, value: str):
        self.sort_order = value

    @rx.event
    def reset_hero_carousel(self):
        self.hero_index = 0
        self.hero_manual_until = 0.0
        self.hero_last_tick = monotonic()

    @rx.event
    def advance_hero_slide(self):
        # rx.moment fires on mount, sometimes twice in development.
        now = monotonic()
        if self.hero_last_tick == 0 or now - self.hero_last_tick < 6:
            if self.hero_last_tick == 0:
                self.hero_last_tick = now
            return
        self.hero_last_tick = now
        if not self.hero_paused and now >= self.hero_manual_until:
            self.hero_index = (self.hero_index + 1) % 5

    @rx.event
    def toggle_hero_pause(self):
        self.hero_paused = not self.hero_paused
        self.hero_last_tick = monotonic()

    @rx.event
    def next_hero_slide(self):
        self.hero_index = (self.hero_index + 1) % 5
        self.hero_last_tick = monotonic()
        self.hero_manual_until = self.hero_last_tick + 8

    @rx.event
    def previous_hero_slide(self):
        self.hero_index = (self.hero_index - 1) % 5
        self.hero_last_tick = monotonic()
        self.hero_manual_until = self.hero_last_tick + 8

    @rx.event
    def select_hero_slide(self, index: int):
        self.hero_index = max(0, min(index, 4))
        self.hero_last_tick = monotonic()
        self.hero_manual_until = self.hero_last_tick + 8

    @rx.event
    def show_featured_brand(self, brand: str):
        self.search_text = ""
        self.brand_filter = brand if brand in {phone["brand"] for phone in self.catalog} else "All"
        self.sort_order = "Recommended"

    @rx.event
    def reset_filters(self):
        self.search_text = ''
        self.brand_filter = 'All'
        self.sort_order = 'Recommended'

    @rx.event
    def set_payment_method(self, value: str):
        self.payment_method = value

    @rx.event
    def set_checkout_address(self, value: str):
        self.checkout_address = value

    @rx.event
    def set_checkout_contact(self, value: str):
        self.checkout_contact = value

    @rx.event
    def open_checkout(self, phone_id: int = 0):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login" if not self.user_id else "/admin/dashboard")
        with SessionLocal() as session:
            user = session.get(User, self.user_id)
            self.checkout_address = (user.address or "") if user else ""
            self.checkout_contact = (user.phone or "") if user else ""
        self.checkout_error = ""
        self.payment_method = "Cash on Delivery"
        self.checkout_phone_id = phone_id
        self.checkout_product = ""
        self.checkout_price = ""
        self.checkout_store_name = ""
        if phone_id:
            with SessionLocal() as session:
                phone = session.get(Phone, phone_id)
                if not phone or not phone.is_active or phone.stock < 1:
                    self.notice = "This phone is currently out of stock."
                    return
                self.checkout_product = f"{phone.brand} {phone.model}"
                self.checkout_store_name = phone.shop.store_name
                self.checkout_price = f"₱{phone.price:,.2f}"
        else:
            self.load_cart()
            if not self.cart:
                self.notice = "Your cart is empty."
                return
            selected_rows = [row for row in self.cart if row["selected"]]
            if not selected_rows:
                self.notice = "Select at least one phone to check out."
                return
            if len({row["shop_id"] for row in selected_rows}) != 1:
                self.notice = "Your cart contains different stores. Remove items until one store remains to check out."
                return
            self.checkout_store_name = selected_rows[0]["store_name"]
        self.checkout_open = True

    @rx.event
    def close_checkout(self, is_open: bool):
        self.checkout_open = is_open
        if not is_open:
            self.checkout_error = ""
            self.payment_method = "Cash on Delivery"
            self.checkout_phone_id = 0
            self.checkout_store_name = ""
            self.checkout_contact = ""

    @rx.event
    def load_profile(self):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login" if not self.user_id else "/admin/dashboard")
        with SessionLocal() as session:
            user = session.get(User, self.user_id)
            if not user or user.role != "customer":
                return rx.redirect("/login")
            self.profile_name, self.profile_email = user.full_name, user.email
            self.profile_phone, self.profile_address = user.phone or "", user.address or ""
        self.profile_message = ""
        self.profile_error = False

    @rx.event
    def save_profile(self, data: dict):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login")
        name = str(data.get("full_name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        phone = str(data.get("phone", "")).strip()
        address = str(data.get("address", "")).strip()
        self.profile_error = True
        if not name or len(name) > 100 or not email or len(email) > 120 or "@" not in email or len(phone) > 20 or len(address) > 65535:
            self.profile_message = "Enter a valid name, email, phone number, and address."
            return
        try:
            with SessionLocal.begin() as session:
                user = session.get(User, self.user_id)
                if not user or user.role != "customer":
                    return rx.redirect("/login")
                if session.scalar(select(User.id).where(User.email == email, User.id != self.user_id)):
                    self.profile_message = "That email is already in use."
                    return
                user.full_name, user.email, user.phone, user.address = name, email, phone, address
        except IntegrityError:
            self.profile_message = "That email is already in use."
            return
        self.full_name = name
        self.profile_name, self.profile_email, self.profile_phone, self.profile_address = name, email, phone, address
        self.profile_error = False
        self.profile_message = "Your profile has been updated."

    @rx.event
    def toggle_favorite(self, phone_id: int):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login")
        try:
            with SessionLocal.begin() as session:
                phone = session.get(Phone, phone_id)
                if not phone or not phone.is_active:
                    return rx.toast.error("This phone is no longer available.", duration=3200)
                row = session.scalar(select(Favorite).where(Favorite.user_id == self.user_id, Favorite.phone_id == phone_id))
                if row:
                    session.delete(row)
                else:
                    session.add(Favorite(user_id=self.user_id, phone_id=phone_id))
        except IntegrityError:
            # Two open tabs may try to save the same phone at once.
            pass
        self.load_catalog()
        return self.load_favorites()

    @rx.event
    def load_favorites(self):
        if self.role != "customer":
            self.favorites = []
            return
        self.favorites = _read_favorites(self.user_id)

    @rx.event
    def load_cart(self):
        if not self.user_id:
            self.cart = []
            self.cart_owner_id = 0
            return
        self._apply_cart(_read_cart(self.user_id))

    def _apply_cart(self, cart: list[CartRow]):
        previous_selection = {row["id"]: row["selected"] for row in self.cart} if self.cart_owner_id == self.user_id else {}
        self.cart = [{**row, "selected": previous_selection.get(row["id"], True)} for row in cart]
        if self.checkout_open and not self.checkout_phone_id:
            selected = [row for row in self.cart if row["selected"]]
            current_ids = {row["id"] for row in self.cart}
            if any(phone_id not in current_ids for phone_id, was_selected in previous_selection.items() if was_selected):
                self.checkout_error = "A selected phone is no longer available. Close checkout and review your cart."
            elif not selected:
                self.checkout_error = "No selected phones are available. Close checkout and review your cart."
            elif any(row["quantity"] > row["stock"] for row in selected):
                self.checkout_error = "Stock changed for an item in your cart. Close checkout and adjust its quantity."
            elif self.checkout_error.startswith("Stock changed for an item in your cart"):
                self.checkout_error = ""
        self.cart_owner_id = self.user_id

    @rx.event
    async def poll_cart(self):
        if self.role != "customer":
            return
        user_id = self.user_id
        cart = await asyncio.to_thread(_read_cart, user_id)
        if self.role == "customer" and self.user_id == user_id:
            self._apply_cart(cart)

    @rx.event
    async def poll_favorites(self):
        if self.role != "customer":
            return
        user_id = self.user_id
        favorites, cart = await asyncio.gather(
            asyncio.to_thread(_read_favorites, user_id), asyncio.to_thread(_read_cart, user_id))
        if self.role == "customer" and self.user_id == user_id:
            self.favorites = favorites
            self._apply_cart(cart)

    @rx.event
    async def poll_orders(self):
        if self.role != "customer":
            return
        user_id = self.user_id
        orders, cart = await asyncio.gather(
            asyncio.to_thread(_read_orders, user_id), asyncio.to_thread(_read_cart, user_id))
        if self.role == "customer" and self.user_id == user_id:
            self.orders = orders
            self._apply_cart(cart)

    @rx.event
    def set_cart_selected(self, phone_id: int, selected: bool):
        if self.role != "customer":
            return
        self.cart = [{**row, "selected": selected} if row["id"] == phone_id else row for row in self.cart]

    @rx.event
    def select_all_cart(self, selected: bool):
        if self.role != "customer":
            return
        self.cart = [{**row, "selected": selected} for row in self.cart]

    @rx.event
    def add_to_cart(self, phone_id: int):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login")
        try:
            with SessionLocal.begin() as session:
                phone = session.get(Phone, phone_id)
                if not phone or not phone.is_active or phone.stock < 1:
                    return rx.toast.error("This phone is out of stock.", duration=3200)
                product_name = f"{phone.brand} {phone.model}"
                row = session.scalar(select(CartItem).where(CartItem.user_id == self.user_id, CartItem.phone_id == phone_id))
                if row:
                    return rx.toast.info(f"{product_name} is already in your cart.",
                                         action=ToastAction(label="View cart", on_click=rx.redirect("/cart")), duration=3200)
                cart_store_ids = set(session.scalars(select(Phone.shop_id).join(CartItem, CartItem.phone_id == Phone.id)
                                                     .where(CartItem.user_id == self.user_id, Phone.is_active.is_(True))).all())
                if cart_store_ids and cart_store_ids != {phone.shop_id}:
                    return rx.toast.info("A product from another store is already in your cart.",
                                         description="Check out or remove it before adding this phone.", duration=4200)
                session.add(CartItem(user_id=self.user_id, phone_id=phone_id, quantity=1))
        except IntegrityError:
            return rx.toast.info("This phone is already in your cart.",
                                 action=ToastAction(label="View cart", on_click=rx.redirect("/cart")), duration=3200)
        self.notice = ""
        self.load_cart()
        return rx.toast.success(f"{product_name} added to cart", description="Ready to review your order.",
                                action=ToastAction(label="View cart", on_click=rx.redirect("/cart")), duration=3200)

    @rx.event
    def set_quantity(self, phone_id: int, quantity: int):
        if self.role != "customer":
            return rx.redirect("/login" if not self.user_id else "/admin/dashboard")
        with SessionLocal() as session:
            item = session.scalar(select(CartItem).where(CartItem.user_id == self.user_id, CartItem.phone_id == phone_id))
            phone = session.get(Phone, phone_id)
            if item and phone:
                if quantity < 1 or phone.stock < 1:
                    session.delete(item)
                else:
                    item.quantity = min(quantity, phone.stock, 20)
                session.commit()
        return self.load_cart()

    @rx.event
    def remove_from_cart(self, phone_id: int):
        if self.role != "customer":
            return rx.redirect("/login" if not self.user_id else "/admin/dashboard")
        with SessionLocal() as session:
            item = session.scalar(select(CartItem).where(CartItem.user_id == self.user_id, CartItem.phone_id == phone_id))
            if item:
                session.delete(item)
                session.commit()
        return self.load_cart()

    @rx.event
    def checkout(self, form_data: dict):
        if not self.user_id or self.role != "customer":
            return rx.redirect("/login")
        name = str(form_data.get("recipient_name", "")).strip()
        contact = str(form_data.get("contact_number", "")).strip()
        address = str(form_data.get("shipping_address", "")).strip()
        method = str(form_data.get("payment_method", "Cash on Delivery"))
        payment_ref = str(form_data.get("payment_ref", "")).strip() or None
        if not name or not contact or not address:
            self.checkout_error = "Fill in the delivery name, contact number, and address."
            return
        if len(name) > 100 or len(contact) > 20 or len(address) > 65535 or (payment_ref and len(payment_ref) > 100):
            self.checkout_error = "Check the length of your delivery details and payment reference."
            return
        if method not in {"Cash on Delivery", "GCash / E-Wallet Simulation", "Bank Transfer Simulation"}:
            self.checkout_error = "Choose a valid payment method."
            return
        if method != "Cash on Delivery" and not payment_ref:
            self.checkout_error = "Enter the simulated payment reference for this payment method."
            return
        try:
            with SessionLocal.begin() as session:
                if self.checkout_phone_id:
                    phone = session.get(Phone, self.checkout_phone_id, with_for_update=True)
                    cart_rows = [(None, phone)] if phone else []
                else:
                    selected_ids = {row["id"] for row in self.cart if row["selected"]} if self.cart_owner_id == self.user_id else set()
                    if not selected_ids:
                        self.checkout_error = "Select at least one phone from your cart."
                        return
                    cart_rows = session.execute(select(CartItem, Phone).join(Phone, CartItem.phone_id == Phone.id)
                                                .where(CartItem.user_id == self.user_id, CartItem.phone_id.in_(selected_ids))
                                                .order_by(Phone.id).with_for_update()).all()
                    if {phone.id for _, phone in cart_rows} != selected_ids:
                        self.checkout_error = "Your cart changed. Close checkout and review your selection."
                        return
                if not cart_rows:
                    self.checkout_error = "This item is unavailable or your cart is empty."
                    return
                shop_ids = {phone.shop_id for _, phone in cart_rows}
                if len(shop_ids) != 1:
                    self.checkout_error = "Your cart has items from different stores. Remove items until one store remains."
                    return
                total = Decimal("0.00")
                for item, phone in cart_rows:
                    quantity = item.quantity if item else 1
                    if quantity > 20:
                        self.checkout_error = "You can buy up to 20 units of each phone per order. Reduce the cart quantity first."
                        return
                    if not phone.is_active or quantity < 1 or phone.stock < quantity:
                        self.checkout_error = f"Stock changed for {phone.brand} {phone.model}; review your selection."
                        return
                    total += phone.price * quantity
                order_shop_id = shop_ids.pop()
                order = Order(user_id=self.user_id, shop_id=order_shop_id, order_number=f"PS-{datetime.now():%y%m%d}-{uuid4().hex[:6].upper()}", total_amount=total,
                              recipient_name=name, contact_number=contact, shipping_address=address, payment_method=method,
                              payment_ref=payment_ref, status="Pending")
                session.add(order)
                session.flush()
                for item, phone in cart_rows:
                    quantity = item.quantity if item else 1
                    phone.stock -= quantity
                    session.add(OrderItem(order_id=order.id, phone_id=phone.id, quantity=quantity, unit_price=phone.price))
                    if item:
                        session.delete(item)
                order_number = order.order_number
        except Exception:
            logger.exception("Checkout failed for customer ID %s", self.user_id)
            self.checkout_error = "Checkout could not be completed. Please review your selection and try again."
            return
        publish_shop_update(order_shop_id)
        self.receipt_number = order_number
        self.receipt_open = True
        self.checkout_open = False
        self.checkout_phone_id = 0
        self.checkout_store_name = ""
        self.checkout_error = ""
        self.payment_method = "Cash on Delivery"
        self.checkout_address = ""
        self.notice = "Order placed successfully."
        try:
            self.load_cart()
            self.load_orders()
        except Exception:
            logger.exception("Order %s was saved, but its view could not refresh", order_number)
        return rx.redirect("/my-orders")

    @rx.event
    def close_receipt(self, is_open: bool):
        self.receipt_open = is_open

    @rx.event
    def load_orders(self):
        if self.role != "customer":
            self.orders = []
            return
        self.orders = _read_orders(self.user_id)
