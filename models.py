"""SQLModel tables for the six-table Phone Store schema."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Column, DateTime, Enum, ForeignKey, Integer, Numeric, Text, UniqueConstraint, text
from sqlmodel import Field, Relationship, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    full_name: str = Field(max_length=100)
    email: str = Field(max_length=120, unique=True, index=True)
    password_hash: str = Field(max_length=255)
    role: str = Field(default="customer", sa_column=Column(Enum("shop", "customer", name="user_role"), nullable=False, server_default="customer", index=True))
    store_name: str = Field(default="", max_length=100)
    phone: str = Field(default="", max_length=20)
    address: str = Field(default="", sa_column=Column(Text, nullable=False))
    created_at: datetime = Field(default=None, sa_column=Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")))

    favorites: list["Favorite"] = Relationship(back_populates="user")
    cart_items: list["CartItem"] = Relationship(back_populates="user")
    orders: list["Order"] = Relationship(back_populates="user", sa_relationship_kwargs={"foreign_keys": "Order.user_id"})
    listings: list["Phone"] = Relationship(back_populates="shop")
    store_orders: list["Order"] = Relationship(back_populates="shop", sa_relationship_kwargs={"foreign_keys": "Order.shop_id"})

    def is_shop_admin(self) -> bool:
        return self.role == "shop"


class Phone(SQLModel, table=True):
    __tablename__ = "phones"
    __table_args__ = (CheckConstraint("price >= 0", name="chk_phones_price"),
                      CheckConstraint("stock >= 0", name="chk_phones_stock"))

    id: int | None = Field(default=None, primary_key=True)
    shop_id: int = Field(sa_column=Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True))
    brand: str = Field(max_length=50, index=True)
    model: str = Field(max_length=100, index=True)
    specs: str = Field(default="", max_length=100)
    condition: str = Field(default="Brand New", sa_column=Column("condition", Enum("Brand New", "Pre-owned", name="phone_condition"), nullable=False, server_default="Brand New"))
    price: Decimal = Field(sa_type=Numeric(10, 2), ge=0)
    stock: int = Field(default=0, sa_column=Column(Integer, nullable=False, server_default="0"))
    description: str = Field(default="", sa_column=Column(Text, nullable=False))
    image_url: str = Field(default="", max_length=255)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default=None, sa_column=Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")))

    favorites: list["Favorite"] = Relationship(back_populates="phone")
    cart_items: list["CartItem"] = Relationship(back_populates="phone")
    order_items: list["OrderItem"] = Relationship(back_populates="phone")
    shop: User = Relationship(back_populates="listings")

    def in_stock(self) -> bool:
        return self.stock > 0 and self.is_active

    def display_price(self) -> str:
        return f"₱{self.price:,.2f}"


class Favorite(SQLModel, table=True):
    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "phone_id", name="uq_favorites_user_phone"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    phone_id: int = Field(sa_column=Column(Integer, ForeignKey("phones.id", ondelete="CASCADE"), nullable=False, index=True))
    created_at: datetime = Field(default=None, sa_column=Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")))

    user: User = Relationship(back_populates="favorites")
    phone: Phone = Relationship(back_populates="favorites")


class CartItem(SQLModel, table=True):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_id", "phone_id", name="uq_cart_user_phone"),
                      CheckConstraint("quantity >= 1", name="chk_cart_quantity"))

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True))
    phone_id: int = Field(sa_column=Column(Integer, ForeignKey("phones.id", ondelete="CASCADE"), nullable=False, index=True))
    quantity: int = Field(default=1, ge=1)
    updated_at: datetime = Field(default=None, sa_column=Column(DateTime, nullable=False,
                                  server_default=text("CURRENT_TIMESTAMP"), onupdate=text("CURRENT_TIMESTAMP")))

    user: User = Relationship(back_populates="cart_items")
    phone: Phone = Relationship(back_populates="cart_items")


class Order(SQLModel, table=True):
    __tablename__ = "orders"
    __table_args__ = (CheckConstraint("total_amount >= 0", name="chk_orders_total"),)

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(sa_column=Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True))
    shop_id: int = Field(sa_column=Column(Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True))
    order_number: str = Field(max_length=30, unique=True, index=True)
    total_amount: Decimal = Field(sa_type=Numeric(10, 2), ge=0)
    recipient_name: str = Field(max_length=100)
    contact_number: str = Field(max_length=20)
    shipping_address: str = Field(sa_column=Column(Text, nullable=False))
    payment_method: str = Field(max_length=50)
    payment_ref: str | None = Field(default=None, max_length=100)
    status: str = Field(default="Pending", sa_column=Column(Enum("Pending", "Confirmed", "Shipped", "Completed", "Cancelled", name="order_status"), nullable=False, server_default="Pending", index=True))
    created_at: datetime = Field(default=None, sa_column=Column(DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP")))

    user: User = Relationship(back_populates="orders", sa_relationship_kwargs={"foreign_keys": "Order.user_id"})
    shop: User = Relationship(back_populates="store_orders", sa_relationship_kwargs={"foreign_keys": "Order.shop_id"})
    items: list["OrderItem"] = Relationship(back_populates="order", sa_relationship_kwargs={"cascade": "all, delete-orphan"})


class OrderItem(SQLModel, table=True):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity >= 1", name="chk_order_items_quantity"),
                      CheckConstraint("unit_price >= 0", name="chk_order_items_unit_price"))

    id: int | None = Field(default=None, primary_key=True)
    order_id: int = Field(sa_column=Column(Integer, ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True))
    phone_id: int = Field(sa_column=Column(Integer, ForeignKey("phones.id", ondelete="RESTRICT"), nullable=False, index=True))
    quantity: int = Field(ge=1)
    unit_price: Decimal = Field(sa_type=Numeric(10, 2), ge=0)

    order: Order = Relationship(back_populates="items")
    phone: Phone = Relationship(back_populates="order_items")

    def line_total(self) -> Decimal:
        return self.unit_price * self.quantity
