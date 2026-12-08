"""LangChain tools for the Billing Desk agent."""

from __future__ import annotations

import json
import uuid

from langchain_core.tools import tool

from db import (
    fetch_invoice,
    fetch_subscription,
    insert_refund_request,
    save_subscription_plan,
)

PLAN_PRICING_CENTS = {
    "starter": 1900,
    "pro": 4900,
    "team": 9900,
}

AUTO_REFUND_LIMIT_CENTS = 5000


@tool
def get_invoice(invoice_id: str) -> str:
    """Fetch an invoice by ID (for example INV-5001) and return amount, status, issue date, and plan."""
    invoice = fetch_invoice(invoice_id)
    if not invoice:
        return json.dumps({"found": False, "error": f"Invoice {invoice_id} was not found."})
    return json.dumps(
        {
            "found": True,
            "invoice_id": invoice["invoice_id"],
            "customer_email": invoice["customer_email"],
            "amount_usd": round(invoice["amount_cents"] / 100, 2),
            "status": invoice["status"],
            "issued_date": invoice["issued_date"],
            "plan_name": invoice["plan_name"],
        }
    )


@tool
def request_refund(invoice_id: str, reason: str) -> str:
    """Request a refund for a paid invoice. Paid invoices at or under $50 are auto-approved; larger amounts require manual billing review."""
    invoice = fetch_invoice(invoice_id)
    if not invoice:
        return json.dumps({"ok": False, "error": f"Invoice {invoice_id} was not found."})
    if invoice["status"] != "paid":
        return json.dumps(
            {
                "ok": False,
                "invoice_id": invoice["invoice_id"],
                "status": invoice["status"],
                "error": f"Only 'paid' invoices can be refunded (current status: '{invoice['status']}').",
            }
        )
    status = "approved" if invoice["amount_cents"] <= AUTO_REFUND_LIMIT_CENTS else "pending_review"
    refund_id = f"REF-{uuid.uuid4().hex[:6].upper()}"
    record = insert_refund_request(
        refund_id=refund_id,
        invoice_id=invoice["invoice_id"],
        customer_email=invoice["customer_email"],
        amount_cents=invoice["amount_cents"],
        reason=reason.strip(),
        status=status,
    )
    return json.dumps({"ok": True, **record})


@tool
def update_subscription_plan(customer_email: str, new_plan: str) -> str:
    """Change a customer's subscription plan. Supported plans are 'starter' ($19/mo), 'pro' ($49/mo), and 'team' ($99/mo)."""
    plan_key = new_plan.strip().lower()
    if plan_key not in PLAN_PRICING_CENTS:
        return json.dumps(
            {
                "updated": False,
                "error": f"Unknown plan '{new_plan}'. Choose one of: starter, pro, team.",
            }
        )
    current = fetch_subscription(customer_email)
    if not current:
        return json.dumps(
            {
                "updated": False,
                "error": f"No subscription found for {customer_email}.",
            }
        )
    if current["plan_name"] == plan_key:
        return json.dumps(
            {
                "updated": False,
                "customer_email": current["customer_email"],
                "plan_name": plan_key,
                "error": f"Customer is already on the '{plan_key}' plan.",
            }
        )
    price_cents = PLAN_PRICING_CENTS[plan_key]
    save_subscription_plan(current["customer_email"], plan_key, price_cents)
    return json.dumps(
        {
            "updated": True,
            "customer_email": current["customer_email"],
            "previous_plan": current["plan_name"],
            "new_plan": plan_key,
            "monthly_price_usd": round(price_cents / 100, 2),
        }
    )


BILLING_DESK_TOOLS = [get_invoice, request_refund, update_subscription_plan]
