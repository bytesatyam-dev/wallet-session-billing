"""The six scenarios required by the assignment."""
from datetime import timedelta
from decimal import Decimal

import time_machine

from consultations.models import BillingCharge, ConsultationSession
from wallet.models import Recharge, WalletTransaction

from .conftest import T0, accepted_session, balance, recharge


def test_1_insufficient_balance_blocks_start(user, provider):
    recharge(user, 249)  # < 5 x 50
    sid = accepted_session(user, provider)

    res = user.client.post(f"/api/sessions/{sid}/start/")

    assert res.status_code == 400
    assert res.data["error"] == "insufficient_balance"
    assert ConsultationSession.objects.get(pk=sid).status == "accepted_by_provider"
    assert balance(user) == Decimal("249.00")


def test_2_happy_path_two_minutes(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        assert user.client.post(f"/api/sessions/{sid}/start/").status_code == 200

        clock.shift(timedelta(minutes=2, seconds=10))
        res = user.client.post(f"/api/sessions/{sid}/bill/")
        assert res.status_code == 200 and res.data["billed_minutes"] == 2

        res = user.client.post(f"/api/sessions/{sid}/end/")

    assert res.status_code == 200
    assert res.data["status"] == "completed"
    assert res.data["ended_by"] == "USER"
    assert res.data["billed_minutes"] == 2
    assert Decimal(res.data["billed_amount"]) == Decimal("100.00")
    assert balance(user) == Decimal("400.00")
    assert WalletTransaction.objects.filter(type="DEBIT").count() == 2


def test_3_balance_runs_out_ends_session(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 290)  # 5 minutes at 50 leaves 40 < 50
        sid = accepted_session(user, provider)
        user.client.post(f"/api/sessions/{sid}/start/")

        clock.shift(timedelta(minutes=5, seconds=5))
        res = user.client.post(f"/api/sessions/{sid}/bill/")

    assert res.data["status"] == "completed"
    assert res.data["ended_by"] == "SYSTEM"
    assert res.data["end_reason"] == "insufficient_balance"
    assert res.data["billed_minutes"] == 5
    assert balance(user) == Decimal("40.00")  # never negative


def test_4_invalid_transition_returns_400(user, provider):
    recharge(user, 500)
    sid = accepted_session(user, provider)  # not started yet

    res = user.client.post(f"/api/sessions/{sid}/end/")

    assert res.status_code == 400
    assert res.data["error"] == "invalid_transition"
    assert ConsultationSession.objects.get(pk=sid).status == "accepted_by_provider"


def test_5_duplicate_recharge_callback_credits_once(user):
    ref = recharge(user, 500)  # first successful callback
    from rest_framework.test import APIClient

    again = APIClient().post(
        "/api/wallet/recharge/callback/", {"reference": ref, "status": "success"}, format="json"
    )

    assert again.status_code == 200
    assert balance(user) == Decimal("500.00")
    assert WalletTransaction.objects.filter(type="CREDIT").count() == 1
    assert Recharge.objects.get(reference=ref).status == "success"


def test_6_duplicate_billing_same_minute(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        user.client.post(f"/api/sessions/{sid}/start/")

        clock.shift(timedelta(minutes=1, seconds=30))
        for _ in range(3):
            assert user.client.post(f"/api/sessions/{sid}/bill/").status_code == 200

    assert balance(user) == Decimal("450.00")  # charged once
    assert BillingCharge.objects.filter(session_id=sid).count() == 1
