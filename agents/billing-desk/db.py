"""SQLite persistence layer for the Billing Desk agent."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "billing.sqlite"


def get_db_path() -> str:
    return os.environ.get("BILLING_DB_PATH") or str(DEFAULT_DB_PATH)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                invoice_id TEXT PRIMARY KEY,
                customer_email TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                status TEXT NOT NULL,
                issued_date TEXT NOT NULL,
                plan_name TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS subscriptions (
                customer_email TEXT PRIMARY KEY,
                plan_name TEXT NOT NULL,
                monthly_price_cents INTEGER NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS refund_requests (
                refund_id TEXT PRIMARY KEY,
                invoice_id TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL
            );
            """
        )
        existing = conn.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
        if existing == 0:
            conn.executemany(
                """
                INSERT INTO invoices (
                    invoice_id, customer_email, amount_cents, status, issued_date, plan_name
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    ("INV-5001", "alice@example.com", 4900, "paid", "2026-11-28", "pro"),
                    ("INV-5002", "bob@example.com", 1900, "paid", "2026-09-10", "starter"),
                    ("INV-5003", "carol@example.com", 9900, "open", "2026-12-01", "team"),
                ],
            )
            conn.executemany(
                """
                INSERT INTO subscriptions (
                    customer_email, plan_name, monthly_price_cents, status
                ) VALUES (?, ?, ?, ?)
                """,
                [
                    ("alice@example.com", "pro", 4900, "active"),
                    ("bob@example.com", "starter", 1900, "active"),
                    ("carol@example.com", "team", 9900, "active"),
                ],
            )
            conn.commit()


def fetch_invoice(invoice_id: str) -> dict[str, Any] | None:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM invoices WHERE UPPER(invoice_id) = UPPER(?)",
            (invoice_id.strip(),),
        ).fetchone()
        return dict(row) if row else None


def fetch_subscription(customer_email: str) -> dict[str, Any] | None:
    init_db()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM subscriptions WHERE LOWER(customer_email) = LOWER(?)",
            (customer_email.strip(),),
        ).fetchone()
        return dict(row) if row else None


def save_subscription_plan(customer_email: str, plan_name: str, monthly_price_cents: int) -> bool:
    init_db()
    with get_connection() as conn:
        cur = conn.execute(
            """
            UPDATE subscriptions
            SET plan_name = ?, monthly_price_cents = ?
            WHERE LOWER(customer_email) = LOWER(?)
            """,
            (plan_name, monthly_price_cents, customer_email.strip()),
        )
        conn.commit()
        return cur.rowcount > 0


def insert_refund_request(
    refund_id: str,
    invoice_id: str,
    customer_email: str,
    amount_cents: int,
    reason: str,
    status: str,
) -> dict[str, Any]:
    init_db()
    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO refund_requests (
                refund_id, invoice_id, customer_email, amount_cents, reason, status
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (refund_id, invoice_id, customer_email, amount_cents, reason, status),
        )
        if status == "approved":
            conn.execute(
                "UPDATE invoices SET status = 'refunded' WHERE UPPER(invoice_id) = UPPER(?)",
                (invoice_id,),
            )
        conn.commit()
    return {
        "refund_id": refund_id,
        "invoice_id": invoice_id,
        "customer_email": customer_email,
        "amount_usd": round(amount_cents / 100, 2),
        "reason": reason,
        "status": status,
    }
