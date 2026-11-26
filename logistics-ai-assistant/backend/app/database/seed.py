"""Deterministic realistic seeding for SQLite (logistics.db)."""

import argparse
import random
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy import func, select

from app.database.connection import get_db_session
from app.database.models import (
    Customer,
    DeliveryPartner,
    DeliveryTracking,
    Order,
    OrderItem,
    Shipment,
)
from app.database.schema import init_databases

CITIES_AND_STATES = [
    ("Chennai", "Tamil Nadu"),
    ("Bengaluru", "Karnataka"),
    ("Mumbai", "Maharashtra"),
    ("Delhi", "Delhi"),
    ("Hyderabad", "Telangana"),
    ("Kochi", "Kerala"),
    ("Coimbatore", "Tamil Nadu"),
    ("Pune", "Maharashtra"),
    ("Kolkata", "West Bengal"),
    ("Ahmedabad", "Gujarat"),
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Ananya", "Diya", "Saanvi", "Aadhya", "Pari", "Myra", "Kavya", "Meera", "Neha", "Priya",
    "Rohan", "Karthik", "Siddharth", "Vikram", "Nikhil", "Sneha", "Pooja", "Divya", "Shruti", "Rahul",
]

LAST_NAMES = [
    "Sharma", "Verma", "Nair", "Iyer", "Reddy", "Patel", "Kulkarni", "Menon", "Das", "Gupta",
    "Rao", "Pillai", "Subramanian", "Joshi", "Malhotra", "Mehta", "Chatterjee", "Banerjee", "Natarajan", "Bhat",
]

PARTNERS = [
    ("BlueDart", "+91-1800-233-1234", "Pan-India Express & Metro Air", 4.7),
    ("Delhivery", "+91-1800-103-6354", "Pan-India Surface & E-Commerce", 4.5),
    ("DTDC", "+91-1800-209-3832", "South & West India Priority", 4.3),
    ("Xpressbees", "+91-1800-258-9200", "Tier 1 & Tier 2 Cities", 4.4),
    ("Ecom Express", "+91-1800-120-2030", "Metro & Regional Logistics", 4.1),
    ("Shadowfax", "+91-1800-212-7423", "Hyperlocal & Same-Day Urban", 4.2),
    ("Ekart Logistics", "+91-1800-420-1111", "National Supply Chain Network", 4.5),
    ("FedEx India", "+91-1800-419-4343", "Metro & Commercial Freight", 4.8),
    ("DHL Express India", "+91-1800-111-345", "Priority Air & Industrial Cargo", 4.9),
    ("India Post SpeedPost", "+91-1800-266-6868", "All India Pin-Code Coverage", 4.0),
]

PRODUCTS = [
    ("Industrial Barcode Scanner", 4250.0),
    ("Thermal Shipping Printer", 8900.0),
    ("Heavy Duty Packing Tape Roll (Pack of 12)", 950.0),
    ("RFID Warehouse Tag Kit (100 pcs)", 3400.0),
    ("Corrugated Export Cartons (50 pcs)", 2750.0),
    ("Smart GPS Cargo Tracker", 6500.0),
    ("Handheld Inventory Terminal", 14500.0),
    ("Pallet Stretch Wrap Film (6 Rolls)", 3100.0),
    ("Digital Weighing Scale 100kg", 5400.0),
    ("Shockproof Foam Inserts (Pack of 40)", 1800.0),
    ("Automated Label Dispenser", 11200.0),
    ("Cold-Chain Insulated Box", 2400.0),
]

ALL_STATUSES = [
    "Pending",
    "Processing",
    "Shipped",
    "In Transit",
    "Out for Delivery",
    "Delivered",
    "Delayed",
    "Returned",
    "Cancelled",
]


def _build_seed_data(reference_time: datetime | None = None) -> dict:
    """Build deterministic seed rows matching all requirements and foreign keys."""
    rng = random.Random(42)
    now = (reference_time or datetime.now()).replace(microsecond=0)

    # 1. 50 Customers
    customers = []
    for cid in range(1, 51):
        first = FIRST_NAMES[(cid - 1) % len(FIRST_NAMES)]
        last = LAST_NAMES[((cid - 1) * 3) % len(LAST_NAMES)]
        city, state = CITIES_AND_STATES[(cid - 1) % len(CITIES_AND_STATES)]
        created_dt = now - timedelta(days=rng.randint(90, 365))
        customers.append(
            {
                "customer_id": cid,
                "customer_name": f"{first} {last}",
                "email": f"{first.lower()}.{last.lower()}.{cid}@logimail.in",
                "phone": f"+91-98{10000000 + cid * 7319 % 89999999:08d}",
                "city": city,
                "state": state,
                "created_at": created_dt.strftime("%Y-%m-%d %H:%M:%S"),
            }
        )

    # 2. 10 Delivery Partners
    partners = []
    for pid, (name, contact, area, rating) in enumerate(PARTNERS, start=1):
        partners.append(
            {
                "partner_id": pid,
                "partner_name": name,
                "contact_number": contact,
                "service_area": area,
                "rating": rating,
            }
        )

    # 3. 100 Orders + 150 Order Items + 100 Shipments + 300 Delivery Tracking records
    # Ensure:
    # - Customers 1..8 get 4-5 orders each so HAVING COUNT(*) > 3 is richly satisfied
    # - Customers 1..4 explicitly get both Delivered and Delayed shipments
    # - All 9 statuses appear prominently
    # - Orders span the past 6 months including current week & current month
    customer_assignments: list[int] = []
    for cid in range(1, 9):
        customer_assignments.extend([cid] * 4)  # 32 orders
    for cid in range(9, 51):
        customer_assignments.append(cid)  # +42 = 74 orders
    while len(customer_assignments) < 100:
        customer_assignments.append(rng.randint(1, 50))
    rng.shuffle(customer_assignments)

    # Build a balanced list of 100 statuses covering all 9 statuses
    status_pool = (
        ["Delivered"] * 38
        + ["Delayed"] * 14
        + ["In Transit"] * 14
        + ["Shipped"] * 8
        + ["Out for Delivery"] * 7
        + ["Processing"] * 6
        + ["Pending"] * 6
        + ["Returned"] * 4
        + ["Cancelled"] * 3
    )
    assert len(status_pool) == 100
    rng.shuffle(status_pool)

    # Force specific customers (1, 2, 3) to have both Delivered and Delayed shipments
    # by assigning statuses deterministically after grouping customer orders
    orders_by_cust: dict[int, list[int]] = {}
    for oid, cid in enumerate(customer_assignments, start=1):
        orders_by_cust.setdefault(cid, []).append(oid)

    order_status_map: dict[int, str] = {}
    remaining_pool = list(status_pool)
    for cid in (1, 2, 3):
        c_orders = orders_by_cust[cid]
        if len(c_orders) >= 2:
            order_status_map[c_orders[0]] = "Delivered"
            remaining_pool.remove("Delivered")
            order_status_map[c_orders[1]] = "Delayed"
            remaining_pool.remove("Delayed")

    for oid in range(1, 101):
        if oid not in order_status_map:
            order_status_map[oid] = remaining_pool.pop(0)

    # Allocate 150 order items across 100 orders (1 item each + 50 extra items)
    item_counts = [1] * 100
    for idx in rng.sample(range(100), 50):
        item_counts[idx] += 1
    assert sum(item_counts) == 150

    orders = []
    order_items = []
    shipments = []
    tracking_records = []

    item_id = 1
    tracking_id = 1
    delivered_this_week_count = 0

    for oid in range(1, 101):
        cid = customer_assignments[oid - 1]
        cust_city = customers[cid - 1]["city"]
        s_status = order_status_map[oid]

        # Choose dates realistically across last 180 days; ensure several Delivered this week & month
        if s_status == "Delivered" and delivered_this_week_count < 6:
            days_ago = rng.randint(2, 6)
            delivered_this_week_count += 1
        elif s_status == "Delivered":
            days_ago = rng.randint(7, 165)
        elif s_status in ("Delayed", "In Transit", "Out for Delivery", "Shipped"):
            days_ago = rng.randint(3, 25)
        elif s_status in ("Pending", "Processing"):
            days_ago = rng.randint(0, 4)
        else:
            days_ago = rng.randint(10, 120)

        order_dt = now - timedelta(days=days_ago, hours=rng.randint(1, 12))
        if order_dt > now:
            order_dt = now - timedelta(hours=2)

        # Build items for this order
        order_total = 0.0
        for _ in range(item_counts[oid - 1]):
            prod_name, unit_price = rng.choice(PRODUCTS)
            qty = rng.randint(1, 4)
            order_total += qty * unit_price
            order_items.append(
                {
                    "item_id": item_id,
                    "order_id": oid,
                    "product_name": prod_name,
                    "quantity": qty,
                    "unit_price": unit_price,
                }
            )
            item_id += 1

        # Map shipment_status -> order_status & payment_status realistically
        if s_status == "Delivered":
            o_status = "Delivered"
            p_status = "Paid"
        elif s_status == "Cancelled":
            o_status = "Cancelled"
            p_status = "Refunded"
        elif s_status == "Returned":
            o_status = "Returned"
            p_status = "Refunded"
        elif s_status == "Pending":
            o_status = "Pending"
            p_status = rng.choice(["Pending", "Paid"])
        elif s_status == "Processing":
            o_status = "Processing"
            p_status = "Paid"
        else:
            o_status = "Shipped"
            p_status = "Paid"

        orders.append(
            {
                "order_id": oid,
                "customer_id": cid,
                "order_date": order_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "total_amount": round(order_total, 2),
                "order_status": o_status,
                "payment_status": p_status,
            }
        )

        # Partner assignment: favor BlueDart, Delhivery, DTDC, etc.
        pid = ((oid - 1) % 10) + 1
        if s_status == "Delayed" and oid % 3 == 0:
            pid = 1  # Ensure BlueDart has some delayed shipments for follow-up queries

        origin_city, _ = rng.choice([c for c in CITIES_AND_STATES if c[0] != cust_city])
        hub_city, _ = rng.choice([c for c in CITIES_AND_STATES if c[0] not in (origin_city, cust_city)])

        ship_dt = order_dt + timedelta(hours=rng.randint(4, 24))
        if ship_dt > now:
            ship_dt = order_dt + timedelta(minutes=30)

        transit_days = rng.randint(2, 6)
        est_dt = ship_dt + timedelta(days=transit_days)

        actual_dt_str: str | None = None
        if s_status == "Delivered":
            # Mix of on-time and slightly late deliveries (for average delivery time & late delivery queries)
            delta_hours = rng.choice([-18, -6, 0, 12, 36, 60])
            act_dt = est_dt + timedelta(hours=delta_hours)
            if act_dt > now:
                act_dt = now - timedelta(hours=rng.randint(1, 10))
            if act_dt <= ship_dt:
                act_dt = ship_dt + timedelta(days=1)
            actual_dt_str = act_dt.strftime("%Y-%m-%d %H:%M:%S")
        elif s_status == "Returned":
            act_dt = min(est_dt + timedelta(days=2), now - timedelta(hours=2))
            if act_dt <= ship_dt:
                act_dt = ship_dt + timedelta(days=1)
            actual_dt_str = act_dt.strftime("%Y-%m-%d %H:%M:%S")
        elif s_status == "Delayed":
            # Ensure estimated_delivery is in the past for delayed shipments
            if est_dt >= now:
                est_dt = now - timedelta(days=rng.randint(1, 3))
                if est_dt <= ship_dt:
                    ship_dt = est_dt - timedelta(days=3)

        tracking_number = f"TRK-IN-{20260000 + oid}"
        shipments.append(
            {
                "shipment_id": oid,
                "order_id": oid,
                "partner_id": pid,
                "origin": origin_city,
                "destination": cust_city,
                "shipment_status": s_status,
                "shipping_date": ship_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "estimated_delivery": est_dt.strftime("%Y-%m-%d %H:%M:%S"),
                "actual_delivery": actual_dt_str,
                "tracking_number": tracking_number,
            }
        )

        # Exactly 3 chronological tracking events per shipment = 300 tracking records
        t1 = ship_dt
        t2 = ship_dt + timedelta(hours=rng.randint(8, 24))
        if t2 > now:
            t2 = t1 + timedelta(minutes=20)
        t3 = t2 + timedelta(hours=rng.randint(8, 36))
        if s_status == "Delivered" and actual_dt_str:
            t3 = datetime.strptime(actual_dt_str, "%Y-%m-%d %H:%M:%S")
            if t2 >= t3:
                t2 = t1 + (t3 - t1) / 2
        elif t3 > now:
            t3 = min(now, t2 + timedelta(minutes=30))

        final_location = cust_city if s_status in ("Delivered", "Out for Delivery") else hub_city
        delay_reason = rng.choice(
            [
                "Heavy monsoon traffic congestion near transit corridor",
                "Linehaul vehicle mechanical inspection at regional hub",
                "Weather clearance delay at sorting facility",
                "High seasonal parcel volume backlog at hub",
            ]
        )

        events = [
            (
                f"{origin_city} Dispatch Center",
                "Pending" if s_status == "Pending" else "Picked Up",
                t1,
                f"Shipment manifest created at {origin_city} warehouse",
            ),
            (
                f"{hub_city} Regional Sorting Hub",
                "Processing" if s_status in ("Pending", "Processing", "Cancelled") else "In Transit",
                t2,
                f"Package scanned and routed via {hub_city} transit hub",
            ),
            (
                f"{final_location} Delivery Hub",
                s_status,
                t3,
                delay_reason
                if s_status == "Delayed"
                else f"Current status updated to {s_status} at {final_location}",
            ),
        ]

        for loc, t_status, ts, remarks in events:
            tracking_records.append(
                {
                    "tracking_id": tracking_id,
                    "shipment_id": oid,
                    "current_location": loc,
                    "tracking_status": t_status,
                    "event_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "remarks": remarks,
                }
            )
            tracking_id += 1

    return {
        "customers": customers,
        "partners": partners,
        "orders": orders,
        "order_items": order_items,
        "shipments": shipments,
        "tracking_records": tracking_records,
    }


def seed_database(
    force: bool = False,
    sqlite_path: Path | None = None,
) -> dict[str, int]:
    """Initialize schema and seed SQLite if empty (or when force=True)."""
    sq_path = init_databases(sqlite_path=sqlite_path)

    with get_db_session(sq_path) as session:
        existing_count = session.scalar(select(func.count(Customer.customer_id))) or 0
        if existing_count > 0 and not force:
            return {
                "customers": existing_count,
                "orders": session.scalar(select(func.count(Order.order_id))) or 0,
                "delivery_partners": session.scalar(select(func.count(DeliveryPartner.partner_id))) or 0,
                "shipments": session.scalar(select(func.count(Shipment.shipment_id))) or 0,
                "delivery_tracking": session.scalar(select(func.count(DeliveryTracking.tracking_id))) or 0,
                "order_items": session.scalar(select(func.count(OrderItem.item_id))) or 0,
            }

        if force and existing_count > 0:
            session.query(DeliveryTracking).delete()
            session.query(OrderItem).delete()
            session.query(Shipment).delete()
            session.query(Order).delete()
            session.query(DeliveryPartner).delete()
            session.query(Customer).delete()
            session.flush()

        data = _build_seed_data()
        session.bulk_insert_mappings(Customer, data["customers"])
        session.bulk_insert_mappings(DeliveryPartner, data["partners"])
        session.bulk_insert_mappings(Order, data["orders"])
        session.bulk_insert_mappings(Shipment, data["shipments"])
        session.bulk_insert_mappings(DeliveryTracking, data["tracking_records"])
        session.bulk_insert_mappings(OrderItem, data["order_items"])

    return {
        "customers": len(data["customers"]),
        "delivery_partners": len(data["partners"]),
        "orders": len(data["orders"]),
        "shipments": len(data["shipments"]),
        "delivery_tracking": len(data["tracking_records"]),
        "order_items": len(data["order_items"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed logistics SQLite database.")
    parser.add_argument("--force", action="store_true", help="Re-seed from scratch")
    args = parser.parse_args()
    counts = seed_database(force=args.force)
    print("Database seeded successfully:", counts)
