-- Relational Logistics Database Schema (SQLite)

CREATE TABLE IF NOT EXISTS Customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS Orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    total_amount REAL NOT NULL,
    order_status TEXT NOT NULL,
    payment_status TEXT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customers(customer_id)
);

CREATE TABLE IF NOT EXISTS Delivery_Partners (
    partner_id INTEGER PRIMARY KEY,
    partner_name TEXT NOT NULL UNIQUE,
    contact_number TEXT NOT NULL,
    service_area TEXT NOT NULL,
    rating REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS Shipments (
    shipment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE,
    partner_id INTEGER NOT NULL,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    shipment_status TEXT NOT NULL,
    shipping_date TEXT NOT NULL,
    estimated_delivery TEXT NOT NULL,
    actual_delivery TEXT,
    tracking_number TEXT NOT NULL UNIQUE,
    FOREIGN KEY (order_id) REFERENCES Orders(order_id),
    FOREIGN KEY (partner_id) REFERENCES Delivery_Partners(partner_id)
);

CREATE TABLE IF NOT EXISTS Delivery_Tracking (
    tracking_id INTEGER PRIMARY KEY,
    shipment_id INTEGER NOT NULL,
    current_location TEXT NOT NULL,
    tracking_status TEXT NOT NULL,
    event_timestamp TEXT NOT NULL,
    remarks TEXT NOT NULL,
    FOREIGN KEY (shipment_id) REFERENCES Shipments(shipment_id)
);

CREATE TABLE IF NOT EXISTS Order_Items (
    item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    FOREIGN KEY (order_id) REFERENCES Orders(order_id)
);
