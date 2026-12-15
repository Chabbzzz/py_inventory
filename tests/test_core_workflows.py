"""Database-level checks for checkout and the live dashboard calculations."""

import asyncio
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from sqlmodel import SQLModel

from models import CartItem, Order, OrderItem, Phone, User
from state.auth_state import AuthState
from state.customer_state import CustomerState
from state.shop_state import ShopState, _read_analytics


class CoreWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                                    poolclass=StaticPool)
        SQLModel.metadata.create_all(self.engine)
        self.sessions = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.sessions.begin() as session:
            shop = User(full_name="Shop", email="shop@test.local", password_hash="x", role="shop",
                        store_name="Test Store", address="")
            customer = User(full_name="Buyer", email="buyer@test.local", password_hash="x",
                            role="customer", address="")
            session.add_all([shop, customer])
            session.flush()
            phone = Phone(shop_id=shop.id, brand="Example", model="Phone", price=Decimal("100.00"),
                          stock=3, specs="", description="")
            session.add(phone)
            session.flush()
            session.add(CartItem(user_id=customer.id, phone_id=phone.id, quantity=2))
            self.shop_id, self.customer_id, self.phone_id = shop.id, customer.id, phone.id

    def tearDown(self):
        self.engine.dispose()

    def checkout_state(self):
        return SimpleNamespace(user_id=self.customer_id, role="customer", checkout_phone_id=0,
                               cart_owner_id=self.customer_id, cart=[{"id": self.phone_id, "selected": True}],
                               checkout_error="", checkout_open=True, receipt_open=False,
                               checkout_store_name="", payment_method="Cash on Delivery",
                               checkout_address="", notice="", load_cart=lambda: None,
                               load_orders=lambda: None)

    def submit(self, state):
        form = {"recipient_name": "Buyer", "contact_number": "09170000000",
                "shipping_address": "Test address", "payment_method": "Cash on Delivery"}
        with patch("state.customer_state.SessionLocal", self.sessions), \
             patch("state.customer_state.publish_shop_update"):
            CustomerState.checkout.fn(state, form)

    def test_checkout_decrements_stock_and_clears_purchased_cart_item(self):
        state = self.checkout_state()
        self.submit(state)
        with self.sessions() as session:
            phone = session.get(Phone, self.phone_id)
            order = session.scalar(select(Order))
            item = session.scalar(select(OrderItem))
            self.assertEqual(phone.stock, 1)
            self.assertEqual(order.total_amount, Decimal("200.00"))
            self.assertEqual(item.quantity, 2)
            self.assertEqual(session.scalars(select(CartItem)).all(), [])
        self.assertEqual(state.checkout_error, "")

    def test_checkout_rejects_insufficient_stock_without_order(self):
        with self.sessions.begin() as session:
            session.get(Phone, self.phone_id).stock = 1
        state = self.checkout_state()
        self.submit(state)
        with self.sessions() as session:
            self.assertEqual(session.get(Phone, self.phone_id).stock, 1)
            self.assertIsNone(session.scalar(select(Order)))
            self.assertEqual(session.scalar(select(CartItem)).quantity, 2)
        self.assertIn("Stock changed", state.checkout_error)

    def test_analytics_reflect_non_cancelled_orders_and_stock_buckets(self):
        with self.sessions.begin() as session:
            session.add(Order(user_id=self.customer_id, shop_id=self.shop_id,
                              order_number="TEST-1", total_amount=Decimal("200.00"),
                              recipient_name="Buyer", contact_number="09170000000",
                              shipping_address="Test", payment_method="Cash on Delivery",
                              status="Pending", created_at=datetime.now(UTC).replace(tzinfo=None)))
        with patch("state.shop_state.SessionLocal", self.sessions):
            sales, stock = _read_analytics(self.shop_id)
        self.assertEqual(sum(point["value"] for point in sales), 200.0)
        self.assertEqual(stock[0]["value"], 1.0)
        self.assertEqual(len(sales), 7)

    def test_cancel_order_restores_stock_only_once(self):
        self.submit(self.checkout_state())
        with self.sessions() as session:
            order_id = session.scalar(select(Order.id))
        admin = SimpleNamespace(role="shop", user_id=self.shop_id, alert="",
                                selected_order_open=False, load_orders=lambda: None,
                                load_inventory=lambda: None)
        with patch("state.shop_state.SessionLocal", self.sessions), \
             patch("state.shop_state.publish_shop_update"):
            ShopState.update_order_status.fn(admin, order_id, "Cancelled")
            ShopState.update_order_status.fn(admin, order_id, "Cancelled")
        with self.sessions() as session:
            self.assertEqual(session.get(Phone, self.phone_id).stock, 3)
            self.assertEqual(session.get(Order, order_id).status, "Cancelled")

    def test_customer_cannot_archive_shop_listing(self):
        visitor = SimpleNamespace(role="customer", user_id=self.customer_id)
        ShopState.archive_phone.fn(visitor, self.phone_id)
        with self.sessions() as session:
            self.assertTrue(session.get(Phone, self.phone_id).is_active)

    def test_public_shop_registration_is_disabled(self):
        visitor = SimpleNamespace(message="")
        with patch.dict("os.environ", {"SHOP_REGISTRATION_ENABLED": "false"}):
            asyncio.run(AuthState.shop_register.fn(visitor, {}))
        self.assertIn("closed", visitor.message)


if __name__ == "__main__":
    unittest.main()
