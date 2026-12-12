from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from wallet.models import Wallet
from wallet.services import debit

from .models import BillingCharge, ConsultationSession as S
from .state_machine import apply_transition


def record_talk_seconds(session: S) -> None:
    """Set talk_seconds = ended_at - started_at (whole seconds). Call when a session completes."""
    session.talk_seconds = max(int((session.ended_at - session.started_at).total_seconds()), 0)


def bill_locked(session: S, now=None) -> S:
    """Bill every completed, unbilled minute. Caller holds the session row lock (inside atomic).

    Idempotent: `billed_minutes` advances under the lock, and (session, minute_index) is unique,
    so the same minute can never be charged twice. Ends the session when the next minute
    cannot be paid.
    """
    if session.status != S.Status.IN_PROGRESS:
        return session
    now = now or timezone.now()
    wallet = Wallet.objects.select_for_update().get(user_id=session.user_id)
    cost = session.per_minute_cost

    elapsed = max((now - session.started_at).total_seconds(), 0)
    due = int(elapsed // 60) - session.billed_minutes

    for _ in range(max(due, 0)):
        if wallet.balance < cost:
            break
        minute = session.billed_minutes + 1
        BillingCharge.objects.create(session=session, minute_index=minute, amount=cost)
        txn = debit(wallet, cost, reference=f"session:{session.pk}:minute:{minute}")
        wallet.balance = txn.balance_after
        session.billed_minutes = minute
        session.billed_amount += cost

    if wallet.balance < cost:
        apply_transition(session, "system_end")
        session.ended_by = S.EndedBy.SYSTEM
        session.end_reason = S.EndReason.INSUFFICIENT_BALANCE
        session.ended_at = session.started_at + timedelta(minutes=session.billed_minutes)
        record_talk_seconds(session)
    session.save()
    return session


@transaction.atomic
def bill_session(session_id: int, now=None) -> S:
    session = S.objects.select_for_update().get(pk=session_id)
    return bill_locked(session, now)


def bill_all_active(now=None) -> int:
    count = 0
    for pk in S.objects.filter(status=S.Status.IN_PROGRESS).values_list("pk", flat=True):
        bill_session(pk, now)
        count += 1
    return count
