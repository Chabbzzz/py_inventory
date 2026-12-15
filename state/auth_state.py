"""Authentication and role-based route guards."""

import asyncio
import os
import bcrypt
import reflex as rx
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from db import SessionLocal
from models import User


def _authenticate(email: str, password: str) -> tuple[int, str, str, str] | None:
    """Keep synchronous MariaDB and bcrypt work off Reflex's event loop."""
    with SessionLocal() as session:
        user = session.scalar(select(User).where(User.email == email))
        try:
            if not user or not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
                return None
        except (ValueError, TypeError):
            return None
        return user.id, user.full_name, user.role, user.store_name or ""


def _create_account(name: str, email: str, password: str, role: str,
                    store_name: str, phone: str, address: str) -> tuple[int, str, str, str] | None:
    password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
    with SessionLocal.begin() as session:
        if session.scalar(select(User.id).where(User.email == email)):
            return None
        user = User(full_name=name, email=email, password_hash=password_hash, role=role,
                    store_name=store_name, phone=phone, address=address)
        session.add(user)
        session.flush()
        return user.id, user.full_name, user.role, user.store_name


class AuthState(rx.State):
    user_id: int = 0
    full_name: str = ""
    role: str = ""
    store_name: str = ""
    message: str = ""
    password_visible: bool = False
    logout_confirmation_open: bool = False

    @rx.event
    def request_logout_confirmation(self):
        self.logout_confirmation_open = True

    @rx.event
    def set_logout_confirmation(self, is_open: bool):
        self.logout_confirmation_open = is_open

    @rx.event
    def toggle_password_visibility(self):
        self.password_visible = not self.password_visible

    @rx.var
    def logged_in(self) -> bool:
        return self.user_id > 0

    @rx.event
    async def login(self, form_data: dict):
        return await self._login_as(form_data, "customer")

    @rx.event
    async def shop_login(self, form_data: dict):
        return await self._login_as(form_data, "shop")

    async def _login_as(self, form_data: dict, expected_role: str):
        self.password_visible = False
        email = str(form_data.get("email", "")).strip().lower()
        password = str(form_data.get("password", ""))
        account = await asyncio.to_thread(_authenticate, email, password)
        if account is None:
            self.message = "Email or password is incorrect."
            return
        if account[2] != expected_role:
            self.message = "Use the shop sign-in page for this account." if account[2] == "shop" else "Use the customer sign-in page for this account."
            return
        self.user_id, self.full_name, self.role, self.store_name = account
        self.message = ""
        return rx.redirect("/admin/dashboard" if self.role == "shop" else "/shop")

    @rx.event
    async def register(self, form_data: dict):
        return await self._register_as(form_data, "customer")

    @rx.event
    async def shop_register(self, form_data: dict):
        if os.getenv("SHOP_REGISTRATION_ENABLED", "false").lower() not in {"1", "true", "yes"}:
            self.message = "Shop registration is closed. Ask the store owner for an administrator account."
            return
        return await self._register_as(form_data, "shop")

    async def _register_as(self, form_data: dict, account_role: str):
        self.password_visible = False
        name = str(form_data.get("full_name", "")).strip()
        email = str(form_data.get("email", "")).strip().lower()
        password = str(form_data.get("password", ""))
        phone = str(form_data.get("phone", "")).strip()
        address = str(form_data.get("address", "")).strip()
        store_name = str(form_data.get("store_name", "")).strip() if account_role == "shop" else ""
        if not name or not email or len(password) < 8:
            self.message = "Enter your name and email, and use a password with at least 8 characters."
            return
        if len(name) > 100 or len(email) > 120 or len(phone) > 20:
            self.message = "Use a name up to 100 characters, email up to 120, and phone number up to 20."
            return
        if account_role == "shop" and (not store_name or len(store_name) > 100):
            self.message = "Enter a store name up to 100 characters."
            return
        if len(password.encode("utf-8")) > 72:
            self.message = "Use a password of at most 72 UTF-8 bytes."
            return
        try:
            # The dedicated event selects the role; form data cannot override it.
            account = await asyncio.to_thread(_create_account, name, email, password,
                                              account_role, store_name, phone, address)
        except IntegrityError:
            account = None
        if account is None:
            self.message = "An account with that email already exists."
            return
        self.user_id, self.full_name, self.role, self.store_name = account
        self.message = ""
        return rx.redirect("/admin/dashboard" if account_role == "shop" else "/shop")

    @rx.event
    def clear_auth_message(self):
        self.message = ""
        self.password_visible = False

    @rx.event
    def require_customer(self):
        if self.user_id == 0:
            return rx.redirect("/login")
        if self.role != "customer":
            return rx.redirect("/admin/dashboard")

    @rx.event
    def require_shop(self):
        if self.user_id == 0:
            return rx.redirect("/admin/login")
        if self.role != "shop":
            return rx.redirect("/shop")

    @rx.event
    def logout(self):
        self.logout_confirmation_open = False
        self.password_visible = False
        destination = "/admin/login" if self.role == "shop" else "/login"
        self.user_id, self.full_name, self.role, self.store_name = 0, "", "", ""
        self.message = ""
        return rx.redirect(destination)
