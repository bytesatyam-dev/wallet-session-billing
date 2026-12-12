from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounts.models import User
from common.errors import ActiveSessionExists, InsufficientBalance, NotFound, PermissionDenied
from wallet.models import Wallet

from .billing import bill_locked, record_talk_seconds
from .models import ConsultationSession as S
from .state_machine import apply_transition

MIN_BALANCE_MULTIPLIER = 5


def get_locked(session_id: int) -> S:
    try:
        return S.objects.select_for_update().get(pk=session_id)
    except S.DoesNotExist:
        raise NotFound("Session not found.")


def _require_owner(session: S, actor):
    if actor.role != User.Role.USER or session.user_id != actor.id:
        raise PermissionDenied("Only the session owner may do this.")


def _require_provider(session: S, actor):
    if actor.role != User.Role.PROVIDER or session.provider_id != actor.id:
        raise PermissionDenied("Only the assigned provider may do this.")


def _is_participant(session: S, actor) -> bool:
    return actor.id in (session.user_id, session.provider_id)


def get_visible(session_id: int, actor) -> S:
    try:
        session = S.objects.get(pk=session_id)
    except S.DoesNotExist:
        raise NotFound("Session not found.")
    if not _is_participant(session, actor):
        raise PermissionDenied("Not your session.")
    return session


def create_session(user) -> S:
    return S.objects.create(user=user)


@transaction.atomic
def assign(session_id: int, actor, provider_id) -> S:
    session = get_locked(session_id)
    _require_owner(session, actor)
    apply_transition(session, "assign")
    try:
        provider = User.objects.get(pk=provider_id, role=User.Role.PROVIDER, provider_profile__isnull=False)
    except (User.DoesNotExist, ValueError, TypeError):
        raise NotFound("Provider not found.")
    session.provider = provider
    session.save()
    return session


@transaction.atomic
def accept(session_id: int, actor) -> S:
    session = get_locked(session_id)
    _require_provider(session, actor)
    apply_transition(session, "accept")
    session.save()
    return session


@transaction.atomic
def start(session_id: int, actor, now=None) -> S:
    session = get_locked(session_id)
    _require_owner(session, actor)
    apply_transition(session, "start")  # 400 if not accepted_by_provider

    if S.objects.filter(user=actor, status=S.Status.IN_PROGRESS).exclude(pk=session.pk).exists():
        raise ActiveSessionExists("User already has an in-progress session.")

    rate = session.provider.provider_profile.per_minute_rate
    wallet = Wallet.objects.select_for_update().get(user=actor)
    required = rate * MIN_BALANCE_MULTIPLIER
    if wallet.balance < required:
        raise InsufficientBalance(
            f"Minimum balance of {required} ({MIN_BALANCE_MULTIPLIER} x {rate}/min) required to start."
        )

    session.per_minute_cost = rate  # fixed for the life of the session
    session.started_at = now or timezone.now()
    session.save()
    return session


@transaction.atomic
def end(session_id: int, actor, now=None) -> S:
    session = get_locked(session_id)
    if not _is_participant(session, actor):
        raise PermissionDenied("Not your session.")
    if session.status != S.Status.IN_PROGRESS:
        apply_transition(session, "end")  # raises InvalidTransition with a clear message
    now = now or timezone.now()
    bill_locked(session, now)  # settle completed minutes first
    if session.status == S.Status.COMPLETED:
        return session  # billing already ended it (insufficient balance)
    apply_transition(session, "end")
    session.ended_by = S.EndedBy.USER if actor.role == User.Role.USER else S.EndedBy.PROVIDER
    session.ended_at = now
    record_talk_seconds(session)
    session.save()
    return session


@transaction.atomic
def cancel(session_id: int, actor) -> S:
    session = get_locked(session_id)
    if not _is_participant(session, actor):
        raise PermissionDenied("Not your session.")
    apply_transition(session, "cancel")
    session.ended_at = timezone.now()
    session.ended_by = S.EndedBy.USER if actor.role == User.Role.USER else S.EndedBy.PROVIDER
    session.save()
    return session


@transaction.atomic
def bill(session_id: int, actor, now=None) -> S:
    session = get_locked(session_id)
    if not _is_participant(session, actor):
        raise PermissionDenied("Not your session.")
    return bill_locked(session, now)
