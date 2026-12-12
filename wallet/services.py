from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from common.errors import InsufficientBalance, NotFound
from .models import Recharge, Wallet, WalletTransaction


def lock_wallet(user_id) -> Wallet:
    """Must be called inside transaction.atomic()."""
    return Wallet.objects.select_for_update().get(user_id=user_id)


@transaction.atomic
def credit(wallet: Wallet, amount: Decimal, reference: str) -> WalletTransaction:
    """Add money. `wallet` must already be locked by the caller or is re-locked here."""
    wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)
    wallet.balance += amount
    wallet.save(update_fields=["balance", "updated_at"])
    return WalletTransaction.objects.create(
        wallet=wallet,
        type=WalletTransaction.Type.CREDIT,
        amount=amount,
        balance_after=wallet.balance,
        reference=reference,
    )


@transaction.atomic
def debit(wallet: Wallet, amount: Decimal, reference: str) -> WalletTransaction:
    """Subtract money; never lets the balance go negative."""
    wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)
    if wallet.balance < amount:
        raise InsufficientBalance("Insufficient wallet balance.")
    wallet.balance -= amount
    wallet.save(update_fields=["balance", "updated_at"])
    return WalletTransaction.objects.create(
        wallet=wallet,
        type=WalletTransaction.Type.DEBIT,
        amount=amount,
        balance_after=wallet.balance,
        reference=reference,
    )


def initiate_recharge(user, amount: Decimal) -> Recharge:
    return Recharge.objects.create(user=user, amount=amount)


@transaction.atomic
def complete_recharge(reference, status: str) -> Recharge:
    """Idempotent: only a pending recharge changes state; the wallet is credited at most once."""
    try:
        recharge = Recharge.objects.select_for_update().get(reference=reference)
    except Recharge.DoesNotExist:
        raise NotFound("Unknown recharge reference.")
    if recharge.status != Recharge.Status.PENDING:
        return recharge  # duplicate / late callback: no-op
    recharge.status = status
    recharge.completed_at = timezone.now()
    recharge.save(update_fields=["status", "completed_at"])
    if status == Recharge.Status.SUCCESS:
        wallet = Wallet.objects.get(user_id=recharge.user_id)
        credit(wallet, recharge.amount, reference=f"recharge:{recharge.reference}")
    return recharge
