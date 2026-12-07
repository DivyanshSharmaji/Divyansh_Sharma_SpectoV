from __future__ import annotations
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone, timedelta
from .config import settings

SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS customers (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, name TEXT NOT NULL, email TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, customer_id TEXT NOT NULL,
 product TEXT NOT NULL, status TEXT NOT NULL, order_date TEXT NOT NULL,
 delivery_date TEXT, amount REAL NOT NULL, tracking_code TEXT,
 FOREIGN KEY(customer_id) REFERENCES customers(id)
);
CREATE TABLE IF NOT EXISTS support_tickets (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, customer_id TEXT NOT NULL,
 order_id TEXT, category TEXT NOT NULL, priority TEXT NOT NULL,
 status TEXT NOT NULL, description TEXT NOT NULL, created_at TEXT NOT NULL,
 updated_at TEXT NOT NULL, resolution TEXT
);
CREATE TABLE IF NOT EXISTS uploaded_files (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, customer_id TEXT,
 filename TEXT NOT NULL, content_type TEXT NOT NULL, stored_path TEXT NOT NULL,
 extracted_text TEXT NOT NULL DEFAULT '', kind TEXT NOT NULL DEFAULT 'attachment',
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document_chunks (
 id INTEGER PRIMARY KEY AUTOINCREMENT, tenant_id TEXT NOT NULL,
 file_id TEXT, source_name TEXT NOT NULL, chunk_text TEXT NOT NULL
);
CREATE VIRTUAL TABLE IF NOT EXISTS document_fts USING fts5(
 chunk_text, source_name UNINDEXED, tenant_id UNINDEXED, file_id UNINDEXED
);
CREATE TABLE IF NOT EXISTS runs (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, customer_id TEXT,
 query_text TEXT NOT NULL, intent TEXT NOT NULL, route_json TEXT NOT NULL,
 model_calls INTEGER NOT NULL, tokens INTEGER NOT NULL, latency_ms REAL NOT NULL,
 api_cost_usd REAL NOT NULL, confidence REAL NOT NULL, escalated INTEGER NOT NULL,
 success INTEGER NOT NULL, mode TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS conversations (
 id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, customer_id TEXT NOT NULL,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS run_feedback (
 id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL UNIQUE,
 resolved INTEGER NOT NULL, note TEXT, created_at TEXT NOT NULL,
 FOREIGN KEY(run_id) REFERENCES runs(id)
);
CREATE TABLE IF NOT EXISTS messages (
 id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT NOT NULL,
 role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT NOT NULL
);
"""

@contextmanager
def get_db():
    conn = sqlite3.connect(settings.database_path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()

def init_db():
    Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
    with get_db() as conn:
        conn.executescript(SCHEMA)
        # Seed only when the demo tenant has no customer yet.
        existing_customer = conn.execute("SELECT 1 FROM customers WHERE id=?", (settings.customer_id,)).fetchone()
        if not existing_customer:
            conn.execute("INSERT INTO customers(id,tenant_id,name,email) VALUES(?,?,?,?)",
                         (settings.customer_id, settings.tenant_id, "Divyansh Demo", "divyansh@example.test"))
        else:
            # Keep the demo name consistent even when an older local database already exists.
            conn.execute("UPDATE customers SET name=?, email=? WHERE id=? AND tenant_id=?",
                         ("Divyansh Demo", "divyansh@example.test", settings.customer_id, settings.tenant_id))
        seeds = [
            ("NR-1001", "cust_001", "Laptop Pro 14", "delivered", 1299.00, "TRK-884201", -1, -2),
            ("NR-1002", "cust_001", "Wireless Mouse", "in_transit", 39.99, "TRK-884202", -2, 1),
            ("NR-1003", "cust_001", "USB-C Dock", "processing", 89.00, "TRK-884203", -1, 5),
        ]
        now = datetime.now(timezone.utc)
        for oid, cid, product, status, amount, tracking, order_delta, delivery_delta in seeds:
            if not conn.execute("SELECT 1 FROM orders WHERE id=?", (oid,)).fetchone():
                order_date = (now + timedelta(days=order_delta)).date().isoformat()
                delivery = (now + timedelta(days=delivery_delta)).date().isoformat()
                conn.execute("""INSERT INTO orders(id,tenant_id,customer_id,product,status,order_date,delivery_date,amount,tracking_code)
                             VALUES(?,?,?,?,?,?,?,?,?)""",
                             (oid, settings.tenant_id, cid, product, status, order_date, delivery, amount, tracking))
        # Seed demo knowledge once.
        if not conn.execute("SELECT 1 FROM document_chunks WHERE tenant_id=?", (settings.tenant_id,)).fetchone():
            policy_docs = [
                ("Return and Replacement Policy", "Customers may request a return or replacement within 10 calendar days after delivery. Items must include accessories and original packaging where possible. Damaged-on-arrival cases require a photo and order verification. Replacement requests are reviewed by support before dispatch. Refunds are never issued automatically by the AI; an authorised support agent must approve them."),
                ("Shipping Policy", "Standard shipping usually takes 3 to 7 business days after dispatch. Tracking information is available once the package is handed to the carrier. Delivery dates are estimates and may change because of carrier delays or local conditions."),
                ("Warranty Policy", "Eligible electronics include a 12-month limited manufacturer warranty from delivery. Accidental damage after delivery is not covered by the standard warranty. A support agent must review warranty claims and confirm eligibility."),
                ("Customer Support FAQ", "Customers can ask for order status, invoice help, returns, replacements, warranty information and delivery estimates. For account or payment disputes, support must verify the customer and route the case to a human agent."),
            ]
            for source, text in policy_docs:
                cur = conn.execute("INSERT INTO document_chunks(tenant_id,file_id,source_name,chunk_text) VALUES(?,?,?,?)",
                                   (settings.tenant_id, None, source, text))
                conn.execute("INSERT INTO document_fts(chunk_text,source_name,tenant_id,file_id) VALUES(?,?,?,?)",
                             (text, source, settings.tenant_id, ""))
        # FTS table may exist but not have rows after a manual reset. Ensure seeded docs in FTS.
        if conn.execute("SELECT count(*) FROM document_fts WHERE tenant_id=?", (settings.tenant_id,)).fetchone()[0] == 0:
            for row in conn.execute("SELECT source_name,chunk_text,file_id FROM document_chunks WHERE tenant_id=?", (settings.tenant_id,)).fetchall():
                conn.execute("INSERT INTO document_fts(chunk_text,source_name,tenant_id,file_id) VALUES(?,?,?,?)",
                             (row["chunk_text"], row["source_name"], settings.tenant_id, row["file_id"] or ""))

def utcnow():
    return datetime.now(timezone.utc).isoformat()
