# LogiAI — Logistics AI SQL Agent

An AI-powered natural-language-to-SQL assistant for querying a relational logistics database using **LangGraph**, **Groq**, **SQLGlot**, **FastAPI**, **SQLite**, and **React + Tailwind CSS**.

## Features

- **Dynamic Schema & Relationship Discovery**: Inspects live SQLite tables, columns, primary keys, foreign keys, and join paths at runtime.
- **Dynamic NL-to-SQL Generation**: Converts plain-English questions (including multi-table JOINs, GROUP BY/HAVING, aggregations, subqueries, and CTEs) into SQL without hardcoded templates.
- **Conversational Greetings & Follow-Ups**: Responds naturally to greetings via LLM and resolves follow-up references (*"them"*, *"only BlueDart shipments"*, *"where are they currently located?"*) into fresh SQL queries.
- **SQL Validation & Read-Only Safety**: Full AST validation with `sqlglot` blocks DDL/DML/multi-statements/system tables, paired with read-only SQLite (`?mode=ro` + `PRAGMA query_only`) execution.
- **Interactive Web UI**: Chat interface with syntax-highlighted SQL viewer, searchable/sortable/exportable results table, and live Database Schema explorer.

## Database Schema

Six interconnected tables in `logistics.db` (SQLite):

- `Customers` (`customer_id` PK, `customer_name`, `email`, `phone`, `city`, `state`, `created_at`) — 50 rows
- `Orders` (`order_id` PK, `customer_id` FK, `order_date`, `total_amount`, `order_status`, `payment_status`) — 100 rows
- `Delivery_Partners` (`partner_id` PK, `partner_name`, `contact_number`, `service_area`, `rating`) — 10 rows
- `Shipments` (`shipment_id` PK, `order_id` FK, `partner_id` FK, `origin`, `destination`, `shipment_status`, `shipping_date`, `estimated_delivery`, `actual_delivery`, `tracking_number`) — 100 rows
- `Delivery_Tracking` (`tracking_id` PK, `shipment_id` FK, `current_location`, `tracking_status`, `event_timestamp`, `remarks`) — 300 rows
- `Order_Items` (`item_id` PK, `order_id` FK, `product_name`, `quantity`, `unit_price`) — 150 rows

## Setup & Run

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your GROQ_API_KEY
python -m app.database.seed --force
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.
