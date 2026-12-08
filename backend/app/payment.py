"""₹100 payment order creation and signature verification (Razorpay + Demo provider)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

import requests

from .config import FIXED_SESSION_PRICE_INR, FIXED_SESSION_PRICE_PAISE, Settings


class PaymentGatewayError(RuntimeError):
    """Raised when creating or verifying an external payment order fails."""


def create_payment_order(
    settings: Settings,
    receipt_ref: str,
    customer_email: str,
) -> dict[str, Any]:
    """Create a ₹100 payment order via Razorpay (if enabled) or built-in Demo mode."""
    if settings.is_razorpay_enabled:
        return _create_razorpay_order(settings, receipt_ref, customer_email)

    demo_order_id = f"order_demo_{secrets.token_hex(8)}"
    return {
        "provider": "demo",
        "order_id": demo_order_id,
        "amount_inr": FIXED_SESSION_PRICE_INR,
        "amount_paise": FIXED_SESSION_PRICE_PAISE,
        "currency": "INR",
        "key_id": "",
        "checkout_hint": "Demo mode active: verify payment via confirm-payment endpoint or /pay/{booking_id}.",
    }


def _create_razorpay_order(
    settings: Settings,
    receipt_ref: str,
    customer_email: str,
) -> dict[str, Any]:
    """Create an order in Razorpay enforcing exact ₹100 (10000 paise)."""
    try:
        resp = requests.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.razorpay_key_id, settings.razorpay_key_secret),
            json={
                "amount": FIXED_SESSION_PRICE_PAISE,
                "currency": "INR",
                "receipt": receipt_ref[:40],
                "notes": {"customer_email": customer_email, "plan": "100_inr_session"},
            },
            timeout=15,
        )
    except requests.RequestException as exc:
        raise PaymentGatewayError(f"Failed to contact Razorpay: {exc}") from exc

    if resp.status_code not in (200, 201):
        raise PaymentGatewayError(
            f"Razorpay order creation failed ({resp.status_code}): {resp.text[:250]}"
        )
    data = resp.json()
    return {
        "provider": "razorpay",
        "order_id": data["id"],
        "amount_inr": FIXED_SESSION_PRICE_INR,
        "amount_paise": int(data.get("amount", FIXED_SESSION_PRICE_PAISE)),
        "currency": data.get("currency", "INR"),
        "key_id": settings.razorpay_key_id,
        "checkout_hint": "Complete payment with Razorpay Checkout and submit order/payment/signature.",
    }


def verify_payment_confirmation(
    settings: Settings,
    booking_provider: str,
    expected_order_id: str,
    submitted_order_id: str,
    payment_id: str,
    signature: str,
) -> tuple[bool, str]:
    """Verify ₹100 payment confirmation according to the booking's payment provider."""
    if booking_provider == "razorpay":
        if not settings.is_razorpay_enabled:
            return False, "Razorpay credentials are not configured on the server."
        if submitted_order_id != expected_order_id:
            return False, "Order ID mismatch."
        if not payment_id or not signature:
            return False, "Razorpay payment_id and signature are required."
        payload = f"{expected_order_id}|{payment_id}".encode("utf-8")
        expected_sig = hmac.new(
            settings.razorpay_key_secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, signature):
            return False, "Invalid Razorpay payment signature."
        return True, payment_id

    if booking_provider == "demo":
        # Never allow demo confirmation if server switched strictly to Razorpay for new orders,
        # only demo-created orders can use demo confirmation.
        if submitted_order_id and submitted_order_id != expected_order_id:
            return False, "Order ID mismatch."
        confirmed_pid = payment_id.strip() or f"pay_demo_{secrets.token_hex(6)}"
        return True, confirmed_pid

    return False, f"Unsupported payment provider: {booking_provider}"
