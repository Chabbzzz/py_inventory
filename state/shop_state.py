"""Shop dashboard, inventory maintenance, order management, and CSV reports."""

import csv
import io
import asyncio
from datetime import UTC, datetime, timedelta
import logging
import os
from decimal import Decimal, InvalidOperation

import reflex as rx
import redis.asyncio as aioredis
from sqlalchemy import func, select

from db import SessionLocal
from models import Order, OrderItem, Phone, User
from state.auth_state import AuthState
from state.view_types import InventoryRow, AdminOrderRow, KPIs, LowStockRow, OrderDetail, ChartPoint
from services.product_images import MAX_BYTES, save_product_image, discard_pending_image
from services.shop_updates import publish_shop_update

logger = logging.getLogger(__name__)
OVERSTOCK_THRESHOLD = 15


def _inventory_row(phone: Phone) -> dict:
    return {"id": phone.id, "brand": phone.brand, "model": phone.model, "specs": phone.specs or "",
            "condition": phone.condition, "price": f"₱{phone.price:,.2f}", "stock": phone.stock,
            "description": phone.description or "", "image_url": phone.image_url or "", "is_active": phone.is_active}


def _read_inventory(shop_id: int) -> list[InventoryRow]:
    with SessionLocal() as session:
        phones = session.scalars(select(Phone).where(Phone.shop_id == shop_id)
                                 .order_by(Phone.is_active.desc(), Phone.brand, Phone.model)).all()
        return [_inventory_row(phone) for phone in phones]


def _read_orders(shop_id: int, limit: int | None = None) -> list[AdminOrderRow]:
    with SessionLocal() as session:
        query = (select(Order, User).join(User, Order.user_id == User.id)
                 .where(Order.shop_id == shop_id).order_by(Order.created_at.desc()))
        if limit is not None:
            query = query.limit(limit)
        rows = session.execute(query).all()
        return [{"id": order.id, "order_number": order.order_number, "customer": user.full_name,
                 "email": user.email, "total": f"₱{order.total_amount:,.2f}",
                 "status": order.status, "payment": order.payment_method,
                 "payment_ref": order.payment_ref or "—", "recipient": order.recipient_name,
                 "contact": order.contact_number, "address": order.shipping_address,
                 "date": order.created_at.strftime("%b %d, %Y %I:%M %p") if order.created_at else ""}
                for order, user in rows]


def _read_dashboard(shop_id: int) -> tuple[KPIs, list[LowStockRow]]:
    with SessionLocal() as session:
        revenue = session.scalar(select(func.coalesce(func.sum(Order.total_amount), 0))
                                 .where(Order.shop_id == shop_id, Order.status != "Cancelled")) or 0
        count = session.scalar(select(func.count(Order.id)).where(Order.shop_id == shop_id)) or 0
        low = session.scalar(select(func.count(Phone.id)).where(
            Phone.shop_id == shop_id, Phone.is_active.is_(True), Phone.stock < 5)) or 0
        active = session.scalar(select(func.count(Phone.id)).where(
            Phone.shop_id == shop_id, Phone.is_active.is_(True))) or 0
        kpis: KPIs = {"revenue": f"₱{revenue:,.2f}", "orders": count,
                      "low_stock": low, "active_phones": active}
        phones = session.scalars(select(Phone).where(
            Phone.shop_id == shop_id, Phone.is_active.is_(True), Phone.stock < 5)
            .order_by(Phone.stock, Phone.brand)).all()
        return kpis, [{"label": f"{phone.brand} {phone.model}", "stock": phone.stock} for phone in phones]


def _read_analytics(shop_id: int) -> tuple[list[ChartPoint], list[ChartPoint]]:
    today = datetime.now(UTC).date()
    first_day = today - timedelta(days=6)
    with SessionLocal() as session:
        daily_rows = session.execute(select(func.date(Order.created_at), func.sum(Order.total_amount))
            .where(Order.shop_id == shop_id, Order.status != "Cancelled", Order.created_at >= first_day)
            .group_by(func.date(Order.created_at))).all()
        daily = {str(day): float(amount) for day, amount in daily_rows}
        stock_values = session.scalars(select(Phone.stock).where(
            Phone.shop_id == shop_id, Phone.is_active.is_(True))).all()
    sales_chart: list[ChartPoint] = [
        {"label": (first_day + timedelta(days=offset)).strftime("%a"),
         "value": daily.get(str(first_day + timedelta(days=offset)), 0.0)}
        for offset in range(7)
    ]
    stock_chart: list[ChartPoint] = [
        {"label": "Low", "value": float(sum(stock < 5 for stock in stock_values))},
        {"label": "Healthy", "value": float(sum(5 <= stock < OVERSTOCK_THRESHOLD for stock in stock_values))},
        {"label": "Over", "value": float(sum(stock >= OVERSTOCK_THRESHOLD for stock in stock_values))},
    ]
    return sales_chart, stock_chart


class ShopState(AuthState):
    inventory: list[InventoryRow] = []
    orders: list[AdminOrderRow] = []
    kpis: KPIs = {"revenue": "₱0.00", "orders": 0, "low_stock": 0, "active_phones": 0}
    low_stock_items: list[LowStockRow] = []
    sales_chart: list[ChartPoint] = []
    stock_chart: list[ChartPoint] = []
    dashboard_loading: bool = False
    stream_error: str = ""
    _watch_generation: int = 0
    alert: str = ""
    editing_id: int = 0
    selected_order: OrderDetail = {"id": 0, "number": "", "status": "", "recipient": "", "contact": "", "address": "", "payment": "", "payment_ref": "", "items": []}
    selected_order_open: bool = False
    editor_brand: str = ""
    editor_model: str = ""
    editor_specs: str = ""
    editor_condition: str = "Brand New"
    editor_price: str = ""
    editor_stock: str = "0"
    editor_description: str = ""
    editor_image_url: str = ""
    editor_open: bool = False
    editor_error: str = ""
    upload_busy: bool = False
    upload_message: str = ""
    _pending_image: str = ""
    inventory_search: str = ""
    inventory_filter: str = "All listings"
    order_search: str = ""
    order_filter: str = "All statuses"

    @rx.var(cache=True)
    def visible_inventory(self) -> list[InventoryRow]:
        query = self.inventory_search.strip().lower()
        return [p for p in self.inventory if query in (p['brand'] + ' ' + p['model'] + ' ' + p['specs']).lower()
                and (self.inventory_filter == 'All listings'
                     or self.inventory_filter == 'Active' and p['is_active']
                     or self.inventory_filter == 'Archived' and not p['is_active']
                     or self.inventory_filter == 'Low stock' and p['is_active'] and p['stock'] < 5
                     or self.inventory_filter == 'Over stock' and p['is_active'] and p['stock'] >= OVERSTOCK_THRESHOLD)]

    @rx.var(cache=True)
    def visible_orders(self) -> list[AdminOrderRow]:
        query = self.order_search.strip().lower()
        return [o for o in self.orders if query in (o['order_number'] + ' ' + o['customer']).lower()
                and (self.order_filter == 'All statuses' or o['status'] == self.order_filter)]

    @rx.event
    def set_inventory_search(self, value: str):
        self.inventory_search = value

    @rx.event
    def set_inventory_filter(self, value: str):
        self.inventory_filter = value

    @rx.event
    def set_order_search(self, value: str):
        self.order_search = value

    @rx.event
    def set_order_filter(self, value: str):
        self.order_filter = value

    @rx.event
    async def upload_image(self, files: list[rx.UploadFile]):
        if self.role != 'shop' or not self.editor_open:
            return
        self.editor_error = ''
        if len(files) != 1:
            self.editor_error = 'Choose one product photo at a time.'
            return
        self.upload_busy = True
        self.upload_message = 'Uploading your photo…'
        yield
        try:
            data = await files[0].read(MAX_BYTES + 1)
            path = await asyncio.to_thread(save_product_image, data)
            discard_pending_image(self._pending_image)
            self._pending_image = path
            self.editor_image_url = path
            self.upload_message = 'Photo ready. Save the listing to publish it.'
        except ValueError as exc:
            self.editor_error = str(exc)
            self.upload_message = ''
        finally:
            self.upload_busy = False
        yield rx.clear_selected_files('product-photo')

    @rx.event
    def remove_editor_image(self):
        discard_pending_image(self._pending_image)
        self._pending_image = ''
        self.editor_image_url = ''
        self.upload_message = ''

    @rx.event
    def load_dashboard(self):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        self.kpis, self.low_stock_items = _read_dashboard(self.user_id)
        self.sales_chart, self.stock_chart = _read_analytics(self.user_id)
        self.load_orders()
        self.load_inventory()

    @rx.event
    def load_inventory(self):
        if self.role != "shop":
            return
        self.inventory = _read_inventory(self.user_id)

    @rx.event
    async def poll_inventory(self):
        if self.role != "shop":
            return
        shop_id = self.user_id
        inventory = await asyncio.to_thread(_read_inventory, shop_id)
        if self.role == "shop" and self.user_id == shop_id:
            self.inventory = inventory

    @rx.event
    async def poll_orders(self):
        if self.role != "shop":
            return
        shop_id = self.user_id
        orders = await asyncio.to_thread(_read_orders, shop_id)
        if self.role == "shop" and self.user_id == shop_id:
            self.orders = orders

    @rx.event
    async def poll_dashboard(self):
        if self.role != "shop":
            return
        shop_id = self.user_id
        dashboard, orders, inventory, analytics = await asyncio.gather(
            asyncio.to_thread(_read_dashboard, shop_id),
            asyncio.to_thread(_read_orders, shop_id),
            asyncio.to_thread(_read_inventory, shop_id),
            asyncio.to_thread(_read_analytics, shop_id))
        if self.role == "shop" and self.user_id == shop_id:
            self.kpis, self.low_stock_items = dashboard
            self.orders = orders
            self.inventory = inventory
            self.sales_chart, self.stock_chart = analytics

    @rx.event(background=True)
    async def watch_shop_updates(self):
        """Push cross-session changes via Redis; refresh periodically if a signal is missed."""
        from phone_store.phone_store import app

        async with self:
            if self.role != "shop":
                return
            self._watch_generation += 1
            generation = self._watch_generation
            shop_id = self.user_id
            client_token = self.router.session.client_token
            route = self.router.page.path.strip("/")
            active = "inventory" if route == "admin/inventory" else "orders" if route == "admin/orders" else "dashboard"
            if active == "dashboard":
                self.inventory = []
            elif active == "inventory":
                self.orders = []
                self.sales_chart, self.stock_chart = [], []
            else:
                self.inventory = []
                self.sales_chart, self.stock_chart = [], []
            self.dashboard_loading = True
            self.stream_error = ""
        client = None
        pubsub = None
        redis_url = os.getenv("REFLEX_REDIS_URL")
        if redis_url:
            try:
                client = aioredis.from_url(redis_url, socket_connect_timeout=2)
                pubsub = client.pubsub()
                await pubsub.subscribe(f"shop-updates:{shop_id}")
            except Exception:
                logger.exception("Shop update subscription failed; using periodic refresh")
                if client:
                    await client.aclose()
                client = pubsub = None
        try:
            while True:
                if client_token not in app.event_namespace.token_to_sid:
                    break
                async with self:
                    if (self.role != "shop" or self.user_id != shop_id or self._watch_generation != generation
                            or (self.router.page.path and not self.router.page.path.lstrip("/").startswith("admin/"))):
                        break
                try:
                    if active == "dashboard":
                        dashboard, orders, analytics = await asyncio.gather(
                            asyncio.to_thread(_read_dashboard, shop_id),
                            asyncio.to_thread(_read_orders, shop_id, 5),
                            asyncio.to_thread(_read_analytics, shop_id))
                    elif active == "inventory":
                        inventory = await asyncio.to_thread(_read_inventory, shop_id)
                    else:
                        orders = await asyncio.to_thread(_read_orders, shop_id)
                    async with self:
                        if self.role != "shop" or self.user_id != shop_id or self._watch_generation != generation:
                            break
                        if active == "dashboard":
                            self.kpis, self.low_stock_items = dashboard
                            self.orders = orders
                            self.sales_chart, self.stock_chart = analytics
                        elif active == "inventory":
                            self.inventory = inventory
                        else:
                            self.orders = orders
                        self.dashboard_loading = False
                        self.stream_error = ""
                except Exception:
                    logger.exception("Shop dashboard refresh failed for shop %s", shop_id)
                    async with self:
                        self.dashboard_loading = False
                        self.stream_error = "Live data is unavailable. Retrying shortly."
                if pubsub:
                    try:
                        await pubsub.get_message(ignore_subscribe_messages=True, timeout=5.0)
                    except Exception:
                        logger.exception("Shop update stream interrupted; using periodic refresh")
                        await pubsub.aclose()
                        await client.aclose()
                        pubsub = client = None
                else:
                    await asyncio.sleep(5)
        finally:
            if pubsub:
                await pubsub.aclose()
            if client:
                await client.aclose()

    @rx.event
    def save_phone(self, form_data: dict):
        if self.role != "shop":
            return rx.redirect("/admin/login")
        if self.upload_busy:
            return
        self.editor_error = ''
        try:
            price = Decimal(str(form_data.get("price", "0")))
            stock = int(form_data.get("stock", 0))
            if not price.is_finite() or price < 0 or price > Decimal('99999999.99') or stock < 0 or stock > 20:
                raise ValueError
        except (InvalidOperation, ValueError):
            self.editor_error = "Enter a valid price and a stock quantity from 0 to 20."
            return
        data = {"brand": str(form_data.get("brand", "")).strip(), "model": str(form_data.get("model", "")).strip(),
                "specs": str(form_data.get("specs", "")).strip(), "condition": str(form_data.get("condition", "Brand New")),
                "price": price, "stock": stock, "description": str(form_data.get("description", "")).strip(),
                "image_url": self.editor_image_url.strip()}
        if not data["brand"] or not data["model"]:
            self.editor_error = "Brand and model are required."
            return
        if data['condition'] not in {'Brand New', 'Pre-owned'}:
            self.editor_error = 'Choose a valid phone condition.'
            return
        for key, limit in {'brand': 50, 'model': 100, 'specs': 100, 'image_url': 255}.items():
            if len(data[key]) > limit:
                self.editor_error = f'{key.replace("_", " ").title()} must be {limit} characters or fewer.'
                return
        if data['image_url'] and not data['image_url'].startswith(('https://', 'http://', '/product_images/')):
            self.editor_error = 'Upload a photo or enter an http:// or https:// image address.'
            return
        with SessionLocal() as session:
            phone = session.get(Phone, self.editing_id) if self.editing_id else Phone()
            if phone is None or (self.editing_id and phone.shop_id != self.user_id):
                self.editor_error = 'This listing no longer exists. Close the editor and refresh.'
                return
            phone.shop_id = self.user_id
            for key, value in data.items():
                setattr(phone, key, value)
            session.add(phone)
            session.commit()
        publish_shop_update(self.user_id)
        if self._pending_image and self._pending_image != data['image_url']:
            discard_pending_image(self._pending_image)
        self._pending_image = ''
        self.editing_id = 0
        self.editor_open = False
        self.editor_brand = self.editor_model = self.editor_specs = self.editor_price = self.editor_description = self.editor_image_url = ""
        self.editor_condition, self.editor_stock = "Brand New", "0"
        self.alert = "Phone listing saved."
        self.load_inventory()

    @rx.event
    def edit_phone(self, phone_id: int):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            phone = session.get(Phone, phone_id)
            if phone and phone.shop_id == self.user_id:
                discard_pending_image(self._pending_image)
                self._pending_image = ''
                self.editor_error = self.upload_message = ''
                self.editing_id = phone.id
                self.editor_brand, self.editor_model, self.editor_specs = phone.brand, phone.model, phone.specs or ""
                self.editor_condition, self.editor_price = phone.condition, str(phone.price)
                self.editor_stock, self.editor_description, self.editor_image_url = str(phone.stock), phone.description or "", phone.image_url or ""
                self.editor_open = True

    @rx.event
    def new_phone(self):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        self.editing_id = 0
        discard_pending_image(self._pending_image)
        self._pending_image = ''
        self.editor_error = self.upload_message = ''
        self.editor_brand = self.editor_model = self.editor_specs = self.editor_price = self.editor_description = self.editor_image_url = ""
        self.editor_condition, self.editor_stock = "Brand New", "0"
        self.editor_open = True

    @rx.event
    def close_editor(self, is_open: bool):
        if self.upload_busy:
            return
        if not is_open:
            discard_pending_image(self._pending_image)
            self._pending_image = ''
        self.editor_open = is_open

    @rx.event
    def set_editor_brand(self, value: str):
        self.editor_brand = value

    @rx.event
    def set_editor_model(self, value: str):
        self.editor_model = value

    @rx.event
    def set_editor_specs(self, value: str):
        self.editor_specs = value

    @rx.event
    def set_editor_condition(self, value: str):
        self.editor_condition = value

    @rx.event
    def set_editor_price(self, value: str):
        self.editor_price = value

    @rx.event
    def set_editor_stock(self, value: str):
        self.editor_stock = value

    @rx.event
    def set_editor_description(self, value: str):
        self.editor_description = value

    @rx.event
    def set_editor_image_url(self, value: str):
        self.editor_image_url = value

    @rx.event
    def archive_phone(self, phone_id: int):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            phone = session.get(Phone, phone_id)
            if phone and phone.shop_id == self.user_id:
                phone.is_active = False
                session.commit()
                publish_shop_update(self.user_id)
        self.load_inventory()

    @rx.event
    def restore_phone(self, phone_id: int):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            phone = session.get(Phone, phone_id)
            if phone and phone.shop_id == self.user_id:
                phone.is_active = True
                session.commit()
                publish_shop_update(self.user_id)
        self.load_inventory()

    @rx.event
    def load_orders(self):
        if self.role != "shop":
            return
        self.orders = _read_orders(self.user_id)

    @rx.event
    def choose_order(self, order_id: int):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            order = session.get(Order, order_id)
            if not order or order.shop_id != self.user_id:
                return
            items = session.execute(select(OrderItem, Phone).join(Phone, OrderItem.phone_id == Phone.id).where(OrderItem.order_id == order_id)).all()
            self.selected_order = {"id": order.id, "number": order.order_number, "status": order.status,
                                   "recipient": order.recipient_name, "contact": order.contact_number,
                                   "address": order.shipping_address, "payment": order.payment_method,
                                   "payment_ref": order.payment_ref or "—",
                                   "items": [f"{p.brand} {p.model} × {i.quantity} @ ₱{i.unit_price:,.2f}" for i, p in items]}
            self.selected_order_open = True

    @rx.event
    def close_order_detail(self, is_open: bool):
        self.selected_order_open = is_open

    @rx.event
    def update_order_status(self, order_id: int, new_status: str):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        transitions = {"Pending": {"Confirmed", "Cancelled"}, "Confirmed": {"Shipped", "Cancelled"},
                       "Shipped": {"Completed"}, "Completed": set(), "Cancelled": set()}
        if new_status not in transitions:
            return
        with SessionLocal.begin() as session:
            order = session.get(Order, order_id, with_for_update=True)
            if not order or order.shop_id != self.user_id:
                return
            if new_status not in transitions.get(order.status, set()):
                self.alert = f"Cannot move an order from {order.status} to {new_status}."
                return
            if new_status == "Cancelled" and order.status != "Cancelled":
                items = session.scalars(select(OrderItem).where(OrderItem.order_id == order_id)).all()
                for item in items:
                    phone = session.get(Phone, item.phone_id, with_for_update=True)
                    if phone:
                        phone.stock += item.quantity
            order.status = new_status
        self.alert = f"Order status updated to {new_status}."
        publish_shop_update(self.user_id)
        self.load_orders()

        if self.selected_order_open and self.selected_order['id'] == order_id:
            self.choose_order(order_id)

    def _csv_download(self, rows: list[dict], filename: str):
        if not rows:
            return rx.download(data="No records available\n", filename=filename)
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
        return rx.download(data=output.getvalue(), filename=filename)

    @rx.event
    def export_inventory(self):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            rows = [_inventory_row(p) for p in session.scalars(select(Phone).where(Phone.shop_id == self.user_id).order_by(Phone.brand, Phone.model)).all()]
        return self._csv_download(rows, "inventory_report.csv")

    @rx.event
    def export_sales(self):
        if self.role != "shop":
            return rx.redirect("/admin/login" if not self.user_id else "/shop")
        with SessionLocal() as session:
            orders = session.execute(select(Order, User).join(User, Order.user_id == User.id).where(Order.shop_id == self.user_id).order_by(Order.created_at.desc())).all()
            rows = [{"order_number": o.order_number, "customer": u.full_name, "email": u.email, "total": o.total_amount,
                     "payment_method": o.payment_method, "payment_ref": o.payment_ref or "", "status": o.status,
                     "created_at": o.created_at.isoformat() if o.created_at else ""} for o, u in orders]
        return self._csv_download(rows, "sales_report.csv")
