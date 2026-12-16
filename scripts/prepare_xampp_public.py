"""Rotate seeded XAMPP demo credentials before publishing the local app.

Run ``python -m scripts.prepare_xampp_public`` to inspect, then add ``--apply``
to prompt for a new shop password and replace any still-default demo customer
passwords with random values. Existing customer rows and orders are retained.
"""

import argparse
import getpass
import secrets

import bcrypt
from sqlalchemy import select

from db import SessionLocal, engine
from models import User


SHOP_EMAIL = "admin@phonestore.local"
DEMO_CUSTOMER_EMAILS = ("customer1@example.com", "customer2@example.com")
DEFAULT_PASSWORD = b"password"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Rotate the seeded demo credentials")
    args = parser.parse_args()

    if engine.url.get_backend_name() != "mysql" or engine.url.host not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("This command only changes the local XAMPP MySQL database.")

    with SessionLocal() as session:
        users = {
            user.email: user
            for user in session.scalars(
                select(User).where(User.email.in_((SHOP_EMAIL, *DEMO_CUSTOMER_EMAILS)))
            )
        }
        shop = users.get(SHOP_EMAIL)
        if shop is None or shop.role != "shop":
            raise RuntimeError(f"Expected shop account {SHOP_EMAIL} was not found.")
        weak_customers = [
            email
            for email in DEMO_CUSTOMER_EMAILS
            if email in users
            and users[email].role == "customer"
            and bcrypt.checkpw(DEFAULT_PASSWORD, users[email].password_hash.encode())
        ]
        shop_uses_default = bcrypt.checkpw(DEFAULT_PASSWORD, shop.password_hash.encode())

    print(f"Shop account still uses the seeded password: {shop_uses_default}")
    print("Demo customer accounts still using it:", ", ".join(weak_customers) or "none")
    if not args.apply:
        print("No changes made. Re-run with --apply to rotate these credentials.")
        return

    password = getpass.getpass("New shop password (12-72 UTF-8 bytes): ")
    if password != getpass.getpass("Confirm new shop password: "):
        raise ValueError("Passwords do not match; no changes made.")
    encoded = password.encode("utf-8")
    if not 12 <= len(encoded) <= 72 or encoded == DEFAULT_PASSWORD:
        raise ValueError("Choose a different password of 12 to 72 UTF-8 bytes; no changes made.")

    with SessionLocal.begin() as session:
        shop = session.scalar(select(User).where(User.email == SHOP_EMAIL))
        if shop is None or shop.role != "shop":
            raise RuntimeError("Shop account changed; no credentials were rotated.")
        shop.password_hash = bcrypt.hashpw(encoded, bcrypt.gensalt()).decode()
        for email in weak_customers:
            customer = session.scalar(select(User).where(User.email == email))
            if customer and customer.role == "customer" and bcrypt.checkpw(
                DEFAULT_PASSWORD, customer.password_hash.encode()
            ):
                customer.password_hash = bcrypt.hashpw(
                    secrets.token_urlsafe(48).encode(), bcrypt.gensalt()
                ).decode()

    print("Shop password changed. Seeded demo customer passwords rotated where still default.")
    print("Customer rows and orders were kept; use registration for new customer logins.")


if __name__ == "__main__":
    main()
