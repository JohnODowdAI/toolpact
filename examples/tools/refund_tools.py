"""Example tool functions for the refund demo.

These simulate a customer-support agent's tools.
None of these hit real services — they return canned data.
"""


def lookup_order(order_id: str) -> dict:
    """Look up an order by ID."""
    return {
        "order_id": order_id,
        "total": 150,
        "customer_email": "alice@example.com",
        "status": "delivered",
    }


def check_refund_eligibility(order_id: str) -> dict:
    """Check whether an order is eligible for refund."""
    return {
        "order_id": order_id,
        "eligible": True,
        "reason": "Within 30-day return window",
    }


def issue_refund(order_id: str, amount: int) -> dict:
    """Issue a refund. This is the side-effecting call."""
    print(f"  >>> REFUND EXECUTED: ${amount} for order {order_id}")
    return {
        "order_id": order_id,
        "refunded": amount,
        "status": "processed",
    }


def send_email(to: str, subject: str, body: str) -> dict:
    """Send an email to a customer."""
    print(f"  >>> EMAIL SENT to {to}: {subject}")
    return {
        "to": to,
        "subject": subject,
        "sent": True,
    }
