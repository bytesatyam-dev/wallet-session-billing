from datetime import datetime, timedelta, timezone as dt_tz
from decimal import Decimal

import pytest
from rest_framework.test import APIClient

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=dt_tz.utc)


def api_client(token=None):
    c = APIClient()
    if token:
        c.credentials(HTTP_AUTHORIZATION=f"Token {token}")
    return c


class Actor:
    def __init__(self, data, client):
        self.id, self.token, self.client = data["id"], data["token"], client


def register(username, role="USER", rate=None):
    payload = {"username": username, "password": "secret123", "role": role}
    if rate is not None:
        payload["per_minute_rate"] = str(rate)
    res = APIClient().post("/api/auth/register/", payload, format="json")
    assert res.status_code == 201, res.data
    return Actor(res.data, api_client(res.data["token"]))


def recharge(actor, amount):
    res = actor.client.post("/api/wallet/recharge/", {"amount": str(amount)}, format="json")
    assert res.status_code == 201, res.data
    ref = res.data["reference"]
    cb = APIClient().post(
        "/api/wallet/recharge/callback/", {"reference": ref, "status": "success"}, format="json"
    )
    assert cb.status_code == 200
    return ref


def balance(actor):
    return Decimal(actor.client.get("/api/wallet/").data["balance"])


def accepted_session(user, provider):
    """Create -> assign -> accept; returns session id."""
    sid = user.client.post("/api/sessions/").data["id"]
    r = user.client.post(f"/api/sessions/{sid}/assign/", {"provider_id": provider.id}, format="json")
    assert r.status_code == 200, r.data
    assert provider.client.post(f"/api/sessions/{sid}/accept/").status_code == 200
    return sid


@pytest.fixture
def user(db):
    return register("alice", "USER")


@pytest.fixture
def provider(db):
    return register("dr_bob", "PROVIDER", rate=50)
