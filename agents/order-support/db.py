"""SQLite persistence layer for the Order Support agent."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "orders.sqlite"


def get_db_path() -> str:
    return os.environ.get("ORDER_DB_PATH") or str(DEFAULT_DB_PATH)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY,
                customer_email TEXT NOT NULL,
                item_name TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                status TEXT NOT NULL,
                tracking_number TEXT,
                carrier TEXT
            );

            CREATE TABLE IF NOT EXISTS support_tickets (
                ticket_id TEXT PRIMARY KEY,
                order_id TEXT,
                customer_email TEXT NOT NULL,
                issue_summary TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'normal',
                status TEXT NOT NULL DEFAULT 'open'
            );
            """
        )
        existing = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if existing == 0:
            conn.executemany(
                """
                INSERT INTO orders (
                    order_id, customer_email, item_name, amount_cents,
                    status, tracking_number, carrier
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        "ORD-1001",
                        "alice@example.com",
                        "Wireless Noise-Canceling Headphones",
                        24900,
                        "processing",
                        None,
                        None,
                    ),
                    (
                        "ORD-1002",
                        "bob@example.com",
                        "Ergonomic Mechanical Keyboard",
                        15900,
                        "shipped",
                        "1Z999AA10123456784",
                        "UPS",
                    ),
                    (
                        "ORD-1003",
                        "carol@example.com",
                        "4K USB-C Monitor",
                        49900,
                        "delivered",
                        "9400111899223344556677",
                        "USPS",
                    ),
                ],
            )
            conn.commit()


def fetch_order(order_id: str) -> dict[str, Any] | None:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE UPPER(order_id) = UPPER(?)",
            (order_id.strip(),),
        ).fetchone()
        return dict(row) if row else None


def update_order_status(order_id: str, new_status: str) -> bool:
    init_db()
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE orders SET status = ? WHERE UPPER(order_id) = UPPER(?)",
            (new_status, order_id.strip()),
        )
        conn.commit()
        return cur.rowcount > 0


def insert_ticket(
    ticket_id: str,
    order_id: str | None,
    customer_email: str,
    issue_summary: str,
    priority: str = "normal",
) -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO support_tickets (
                ticket_id, order_id, customer_email, issue_summary, priority, status
            ) VALUES (?, ?, ?, ?, ?, 'open')
            """,
            (ticket_id, order_id, customer_email, issue_summary, priority),
        )
        conn.commit()
    return {
        "ticket_id": ticket_id,
        "order_id": order_id,
        "customer_email": customer_email,
        "issue_summary": issue_summary,
        "priority": priority,
        "status": "open",
    }
