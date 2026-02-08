import json
from unittest.mock import patch, MagicMock
from app.stripe_billing import update_user_plan_from_subscription
from app.models import User


def test_webhook_no_signature(client):
    resp = client.post("/billing/webhook", content=b'{}')
    assert resp.status_code == 400


def test_update_plan_from_subscription_active(db_session, test_user):
    test_user.stripe_customer_id = "cus_test123"
    db_session.commit()

    event_data = {
        "data": {
            "object": {
                "customer": "cus_test123",
                "status": "active",
                "id": "sub_test123",
                "items": {
                    "data": [{"price": {"id": ""}}]
                },
            }
        }
    }

    with patch("app.stripe_billing.get_settings") as mock_settings:
        mock_settings.return_value.stripe_starter_price_id = "price_starter"
        mock_settings.return_value.stripe_pro_price_id = "price_pro"
        event_data["data"]["object"]["items"]["data"][0]["price"]["id"] = "price_starter"
        update_user_plan_from_subscription(event_data, db_session)

    db_session.refresh(test_user)
    assert test_user.plan == "starter"
    assert test_user.stripe_subscription_id == "sub_test123"


def test_update_plan_canceled(db_session, test_user):
    test_user.stripe_customer_id = "cus_test456"
    test_user.plan = "pro"
    db_session.commit()

    event_data = {
        "data": {
            "object": {
                "customer": "cus_test456",
                "status": "canceled",
                "id": "sub_test456",
            }
        }
    }

    update_user_plan_from_subscription(event_data, db_session)
    db_session.refresh(test_user)
    assert test_user.plan == "free"


def test_checkout_unauthenticated(client):
    resp = client.post("/billing/checkout", data={"plan": "starter"})
    assert resp.status_code == 401


def test_checkout_invalid_plan(auth_client):
    resp = auth_client.post("/billing/checkout", data={"plan": "invalid"})
    assert resp.status_code == 400
