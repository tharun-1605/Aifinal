"""SQLAlchemy ORM models for the six interconnected logistics tables."""

from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Base declarative class for all ORM models."""


class Customer(Base):
    __tablename__ = "Customers"

    customer_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)

    orders: Mapped[list["Order"]] = relationship(
        back_populates="customer", cascade="all, delete-orphan"
    )


class Order(Base):
    __tablename__ = "Orders"

    order_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Customers.customer_id"), nullable=False
    )
    order_date: Mapped[str] = mapped_column(String(40), nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    order_status: Mapped[str] = mapped_column(String(50), nullable=False)
    payment_status: Mapped[str] = mapped_column(String(50), nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="orders")
    shipment: Mapped["Shipment | None"] = relationship(
        back_populates="order", uselist=False, cascade="all, delete-orphan"
    )
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class DeliveryPartner(Base):
    __tablename__ = "Delivery_Partners"

    partner_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    contact_number: Mapped[str] = mapped_column(String(30), nullable=False)
    service_area: Mapped[str] = mapped_column(String(200), nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)

    shipments: Mapped[list["Shipment"]] = relationship(back_populates="partner")


class Shipment(Base):
    __tablename__ = "Shipments"

    shipment_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Orders.order_id"), nullable=False, unique=True
    )
    partner_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Delivery_Partners.partner_id"), nullable=False
    )
    origin: Mapped[str] = mapped_column(String(100), nullable=False)
    destination: Mapped[str] = mapped_column(String(100), nullable=False)
    shipment_status: Mapped[str] = mapped_column(String(50), nullable=False)
    shipping_date: Mapped[str] = mapped_column(String(40), nullable=False)
    estimated_delivery: Mapped[str] = mapped_column(String(40), nullable=False)
    actual_delivery: Mapped[str | None] = mapped_column(String(40), nullable=True)
    tracking_number: Mapped[str] = mapped_column(String(60), nullable=False, unique=True)

    order: Mapped["Order"] = relationship(back_populates="shipment")
    partner: Mapped["DeliveryPartner"] = relationship(back_populates="shipments")
    tracking_events: Mapped[list["DeliveryTracking"]] = relationship(
        back_populates="shipment", cascade="all, delete-orphan"
    )


class DeliveryTracking(Base):
    __tablename__ = "Delivery_Tracking"

    tracking_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shipment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Shipments.shipment_id"), nullable=False
    )
    current_location: Mapped[str] = mapped_column(String(150), nullable=False)
    tracking_status: Mapped[str] = mapped_column(String(50), nullable=False)
    event_timestamp: Mapped[str] = mapped_column(String(40), nullable=False)
    remarks: Mapped[str] = mapped_column(Text, nullable=False)

    shipment: Mapped["Shipment"] = relationship(back_populates="tracking_events")


class OrderItem(Base):
    __tablename__ = "Order_Items"

    item_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("Orders.order_id"), nullable=False
    )
    product_name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items")
