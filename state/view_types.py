"""Typed frontend records so Reflex can compile expressions safely."""
from typing import TypedDict

class PhoneRow(TypedDict):
    id: int
    shop_id: int
    store_name: str
    brand: str
    model: str
    specs: str
    condition: str
    price: float
    price_label: str
    stock: int
    description: str
    image_url: str
    favorite: bool

class CartRow(PhoneRow):
    selected: bool
    quantity: int
    line_total: float
    line_total_label: str

class InventoryRow(TypedDict):
    id: int
    brand: str
    model: str
    specs: str
    condition: str
    price: str
    stock: int
    description: str
    image_url: str
    is_active: bool

class CustomerOrderRow(TypedDict):
    id: int
    store_name: str
    order_number: str
    total: str
    status: str
    date: str
    recipient: str
    payment_method: str
    payment_ref: str
    items: list[str]

class AdminOrderRow(TypedDict):
    id: int
    order_number: str
    customer: str
    email: str
    total: str
    status: str
    payment: str
    payment_ref: str
    recipient: str
    contact: str
    address: str
    date: str

class OrderDetail(TypedDict):
    id: int
    number: str
    status: str
    recipient: str
    contact: str
    address: str
    payment: str
    payment_ref: str
    items: list[str]

class KPIs(TypedDict):
    revenue: str
    orders: int
    low_stock: int
    active_phones: int

class LowStockRow(TypedDict):
    label: str
    stock: int

class ChartPoint(TypedDict):
    label: str
    value: float
