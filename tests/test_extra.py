from datetime import timedelta
from decimal import Decimal

import pytest
import time_machine
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from accounts.models import ProviderProfile
from common.errors import InsufficientBalance
from consultations.billing import bill_all_active
from consultations.models import ConsultationSession
from wallet.models import Wallet
from wallet.services import credit, debit

from .conftest import T0, accepted_session, balance, recharge, register


def start(actor, sid):
    return actor.client.post(f"/api/sessions/{sid}/start/")


def test_second_active_session_rejected(user, provider):
    recharge(user, 1000)
    s1 = accepted_session(user, provider)
    s2 = accepted_session(user, provider)
    assert start(user, s1).status_code == 200
    res = start(user, s2)
    assert res.status_code == 400 and res.data["error"] == "active_session_exists"


def test_partial_unique_constraint_blocks_second_in_progress(user, provider):
    u = Wallet.objects.get(user_id=user.id).user
    ConsultationSession.objects.create(user=u, status="in_progress")
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsultationSession.objects.create(user=u, status="in_progress")


def test_rate_fixed_after_start(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 1000)
        sid = accepted_session(user, provider)
        start(user, sid)
        ProviderProfile.objects.filter(user_id=provider.id).update(per_minute_rate=Decimal("200"))
        clock.shift(timedelta(minutes=2))
        res = user.client.post(f"/api/sessions/{sid}/bill/")
    assert Decimal(res.data["per_minute_cost"]) == Decimal("50.00")
    assert balance(user) == Decimal("900.00")


def test_catch_up_after_missed_ticks_stops_at_balance(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 250)
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(minutes=7))
        res = user.client.post(f"/api/sessions/{sid}/bill/")
    assert res.data["billed_minutes"] == 5
    assert res.data["ended_by"] == "SYSTEM"
    assert balance(user) == Decimal("0.00")


def test_provider_end_sets_ended_by_and_partial_minute_free(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(minutes=1, seconds=59))
        res = provider.client.post(f"/api/sessions/{sid}/end/")
    assert res.data["ended_by"] == "PROVIDER"
    assert res.data["billed_minutes"] == 1
    assert balance(user) == Decimal("450.00")


def test_roles_and_ownership_enforced(user, provider):
    other = register("mallory", "USER")
    sid = user.client.post("/api/sessions/").data["id"]
    assert provider.client.post("/api/sessions/").status_code == 403  # provider cannot create
    assert other.client.post(f"/api/sessions/{sid}/assign/", {"provider_id": provider.id}, format="json").status_code == 403
    user.client.post(f"/api/sessions/{sid}/assign/", {"provider_id": provider.id}, format="json")
    assert user.client.post(f"/api/sessions/{sid}/accept/").status_code == 403  # owner is not provider
    assert other.client.get(f"/api/sessions/{sid}/").status_code == 403
    assert APIClient().get(f"/api/sessions/{sid}/").status_code == 401


def test_failed_then_success_callback_does_not_credit(user):
    ref = user.client.post("/api/wallet/recharge/", {"amount": "100"}, format="json").data["reference"]
    c = APIClient()
    c.post("/api/wallet/recharge/callback/", {"reference": ref, "status": "failed"}, format="json")
    c.post("/api/wallet/recharge/callback/", {"reference": ref, "status": "success"}, format="json")
    assert balance(user) == Decimal("0.00")


def test_debit_cannot_overdraw_and_db_rejects_negative(user):
    wallet = Wallet.objects.get(user_id=user.id)
    credit(wallet, Decimal("40"), "t:1")
    with pytest.raises(InsufficientBalance):
        debit(wallet, Decimal("50"), "t:2")
    assert Wallet.objects.get(pk=wallet.pk).balance == Decimal("40.00")
    with pytest.raises(IntegrityError), transaction.atomic():
        Wallet.objects.filter(pk=wallet.pk).update(balance=Decimal("-1"))


def test_management_command_bills_all_active(user, provider):
    with time_machine.travel(T0, tick=False) as clock:
        recharge(user, 500)
        sid = accepted_session(user, provider)
        start(user, sid)
        clock.shift(timedelta(minutes=3))
        assert bill_all_active() == 1
    assert balance(user) == Decimal("350.00")


def test_cancel_pre_start_ok_in_progress_rejected(user, provider):
    recharge(user, 500)
    s1 = user.client.post("/api/sessions/").data["id"]
    assert user.client.post(f"/api/sessions/{s1}/cancel/").data["status"] == "cancelled"
    s2 = accepted_session(user, provider)
    start(user, s2)
    res = user.client.post(f"/api/sessions/{s2}/cancel/")
    assert res.status_code == 400 and res.data["error"] == "invalid_transition"
