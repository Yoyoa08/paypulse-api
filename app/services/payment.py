import hashlib
import hmac
import httpx
import stripe
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings

stripe.api_key = settings.STRIPE_SECRET_KEY
PAYSTACK_BASE_URL = "https://api.paystack.co"


async def create_stripe_checkout_session(
    db: AsyncSession,
    order_id,
    amount: float,
    currency: str,
    customer_email: str,
):
    try:
        checkout_session = stripe.checkout.Session.create(
            metadata={
                "order_id": str(order_id),
            },
            line_items=[
                {
                    "price_data": {
                        "currency": currency.lower(),
                        "product_data": {
                            "name": f"PayPulse Order #{order_id}",
                        },
                        "unit_amount": int(round(float(amount) * 100)),
                    },
                    "quantity": 1,
                }
            ],
            mode="payment",
            customer_email=customer_email,
            success_url="https://example.com/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url="https://example.com/cancel",
        )

        return {
            "checkout_url": checkout_session.url,
            "session_id": checkout_session.id,
        }

    except stripe.error.StripeError as e:
        raise ValueError(f"Stripe API Error: {e.user_message}")


async def create_paystack_checkout_session(
    db: AsyncSession,
    order_id,
    amount: float,
    currency: str,
    customer_email: str,
):
    if not settings.PAYSTACK_SECRET_KEY:
        raise ValueError("Paystack secret key is not configured")

    # Paystack expects amounts in the lowest currency unit (kobo for NGN, cents for USD)
    amount_minor = int(round(float(amount) * 100))

    headers = {
        "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "email": customer_email,
        "amount": amount_minor,
        "currency": currency.upper(),
        "metadata": {
            "order_id": str(order_id),
        },
        "callback_url": "https://example.com/success",
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"{PAYSTACK_BASE_URL}/transaction/initialize",
            json=payload,
            headers=headers,
        )

    data = response.json()
    if response.status_code != 200 or not data.get("status"):
        raise ValueError(
            f"Paystack API Error: {data.get('message', 'Failed to initialize transaction')}"
        )

    tx_data = data["data"]
    return {
        "checkout_url": tx_data["authorization_url"],
        "session_id": tx_data["reference"],
    }


def verify_paystack_signature(raw_body: bytes, signature: str) -> bool:
    secret = settings.PAYSTACK_WEBHOOK_SECRET or settings.PAYSTACK_SECRET_KEY
    if not secret or not signature:
        return False

    computed = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha512,
    ).hexdigest()

    return hmac.compare_digest(computed, signature)