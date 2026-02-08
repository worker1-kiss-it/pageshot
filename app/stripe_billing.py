import stripe
from app.config import get_settings
from sqlalchemy.orm import Session
from app.models import User


def get_stripe():
    settings = get_settings()
    stripe.api_key = settings.stripe_secret_key
    return stripe


def create_checkout_session(user: User, plan: str, db: Session) -> str | None:
    """Create a Stripe checkout session for the given plan."""
    settings = get_settings()
    s = get_stripe()

    price_id = {
        "starter": settings.stripe_starter_price_id,
        "pro": settings.stripe_pro_price_id,
    }.get(plan)

    if not price_id:
        return None

    # Create or reuse Stripe customer
    if not user.stripe_customer_id:
        customer = s.Customer.create(email=user.email)
        user.stripe_customer_id = customer.id
        db.commit()

    session = s.checkout.Session.create(
        customer=user.stripe_customer_id,
        payment_method_types=["card"],
        line_items=[{"price": price_id, "quantity": 1}],
        mode="subscription",
        success_url=f"{settings.base_url}/dashboard?checkout=success",
        cancel_url=f"{settings.base_url}/dashboard?checkout=cancel",
        metadata={"user_id": str(user.id), "plan": plan},
    )
    return session.url


def handle_webhook_event(payload: bytes, sig_header: str) -> dict:
    """Process a Stripe webhook event. Returns event data."""
    settings = get_settings()
    s = get_stripe()

    event = s.Webhook.construct_event(
        payload, sig_header, settings.stripe_webhook_secret
    )
    return event


def update_user_plan_from_subscription(event_data: dict, db: Session):
    """Update user plan based on Stripe subscription event."""
    subscription = event_data["data"]["object"]
    customer_id = subscription.get("customer")
    status = subscription.get("status")

    user = db.query(User).filter(User.stripe_customer_id == customer_id).first()
    if not user:
        return

    if status == "active":
        # Determine plan from price
        settings = get_settings()
        items = subscription.get("items", {}).get("data", [])
        if items:
            price_id = items[0].get("price", {}).get("id")
            if price_id == settings.stripe_starter_price_id:
                user.plan = "starter"
            elif price_id == settings.stripe_pro_price_id:
                user.plan = "pro"
        user.stripe_subscription_id = subscription.get("id")
    elif status in ("canceled", "unpaid", "past_due"):
        user.plan = "free"
        user.stripe_subscription_id = None

    db.commit()
