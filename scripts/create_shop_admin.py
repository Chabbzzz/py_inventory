"""Create the first production shop account or rotate an existing shop password.

Usage: SHOP_ADMIN_EMAIL=... SHOP_ADMIN_PASSWORD=... SHOP_ADMIN_NAME=... \
       SHOP_STORE_NAME=... python -m scripts.create_shop_admin
"""

import os

import bcrypt
from sqlalchemy import select

from db import SessionLocal
from models import User


def main() -> None:
    if not os.getenv("DATABASE_URL", "").startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        raise RuntimeError("Set DATABASE_URL to the intended Neon database before provisioning an admin.")
    email = os.environ["SHOP_ADMIN_EMAIL"].strip().lower()
    password = os.environ["SHOP_ADMIN_PASSWORD"]
    name = os.getenv("SHOP_ADMIN_NAME", "Store Administrator").strip()
    store_name = os.getenv("SHOP_STORE_NAME", "Nova Mobile").strip()
    if not email or "@" not in email or not name or not store_name or not 12 <= len(password.encode()) <= 72:
        raise ValueError("Use a valid email, names, and a password of 12 to 72 UTF-8 bytes.")
    with SessionLocal.begin() as session:
        existing = session.scalar(select(User).where(User.email == email))
        if existing and existing.role != "shop":
            raise ValueError("This email belongs to a customer; no changes were made.")
        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        if existing:
            existing.password_hash = password_hash
        else:
            session.add(User(email=email, full_name=name, store_name=store_name,
                             password_hash=password_hash, role="shop", phone="", address=""))
    print("Shop administrator provisioned.")


if __name__ == "__main__":
    main()
