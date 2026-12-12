"""Real concurrent requests. Only meaningful on PostgreSQL (SQLite has no row locks)."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal

import pytest
import time_machine
from django.db import connection, connections

from consultations.billing import bill_session
from consultations.models import BillingCharge
from wallet.models import Wallet, WalletTransaction
from wallet.services import complete_recharge

from .conftest import T0, accepted_session, recharge, register

pytestmark = pytest.mark.skipif(
    connection.vendor != "postgresql", reason="needs PostgreSQL row locks"
)


def run_parallel(fn, n=6):
    def wrapped():
        try:
            return fn()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=n) as pool:
        return [f.result() for f in [pool.submit(wrapped) for _ in range(n)]]


@pytest.mark.django_db(transaction=True)
def test_concurrent_billing_charges_each_minute_once():
    user, provider = register("alice", "USER"), register("bob", "PROVIDER", rate=50)
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        user.client.post(f"/api/sessions/{sid}/start/")
        clock.shift(timedelta(minutes=2, seconds=10))
        now = T0 + timedelta(minutes=2, seconds=10)
        run_parallel(lambda: bill_session(sid, now))
    assert BillingCharge.objects.filter(session_id=sid).count() == 2
    assert Wallet.objects.get(user_id=user.id).balance == Decimal("400.00")


@pytest.mark.django_db(transaction=True)
def test_concurrent_recharge_callbacks_credit_once():
    user = register("carol", "USER")
    ref = user.client.post("/api/wallet/recharge/", {"amount": "500"}, format="json").data["reference"]
    run_parallel(lambda: complete_recharge(ref, "success"))
    assert Wallet.objects.get(user_id=user.id).balance == Decimal("500.00")
    assert WalletTransaction.objects.filter(type="CREDIT").count() == 1
