"""LangChain tools for the Order Support agent."""

from __future__ import annotations

import json
import uuid

from langchain_core.tools import tool

from db import fetch_order, insert_ticket, update_order_status


@tool
def lookup_order(order_id: str) -> str:
    """Look up an order by its order ID (for example ORD-1001) and return status, item, amount, and tracking details."""
    order = fetch_order(order_id)
    if not order:
        return json.dumps({"found": False, "error": f"Order {order_id} was not found."})
    return json.dumps(
        {
            "found": True,
            "order_id": order["order_id"],
            "customer_email": order["customer_email"],
            "item_name": order["item_name"],
            "amount_usd": round(order["amount_cents"] / 100, 2),
            "status": order["status"],
            "carrier": order["carrier"],
            "tracking_number": order["tracking_number"],
        }
    )


@tool
def cancel_order(order_id: str, reason: str) -> str:
    """Cancel an order if and only if its current status is 'processing'. Shipped or delivered orders cannot be cancelled."""
    order = fetch_order(order_id)
    if not order:
        return json.dumps({"cancelled": False, "error": f"Order {order_id} was not found."})
    if order["status"] != "processing":
        return json.dumps(
            {
                "cancelled": False,
                "order_id": order["order_id"],
                "status": order["status"],
                "error": (
                    f"Order {order['order_id']} is already '{order['status']}' and cannot be cancelled. "
                    "Offer to open a support ticket for a return or delivery issue instead."
                ),
            }
        )
    update_order_status(order["order_id"], "cancelled")
    return json.dumps(
        {
            "cancelled": True,
            "order_id": order["order_id"],
            "previous_status": "processing",
            "new_status": "cancelled",
            "reason": reason,
        }
    )


@tool
def create_support_ticket(
    customer_email: str,
    issue_summary: str,
    order_id: str = "",
    priority: str = "normal",
) -> str:
    """Create a support ticket for shipping issues, damaged items, or escalations. Priority must be 'low', 'normal', or 'high'."""
    normalized_priority = priority.lower().strip()
    if normalized_priority not in {"low", "normal", "high"}:
        normalized_priority = "normal"
    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
    ticket = insert_ticket(
        ticket_id=ticket_id,
        order_id=order_id.strip() or None,
        customer_email=customer_email.strip(),
        issue_summary=issue_summary.strip(),
        priority=normalized_priority,
    )
    return json.dumps({"created": True, **ticket})


ORDER_SUPPORT_TOOLS = [lookup_order, cancel_order, create_support_ticket]
