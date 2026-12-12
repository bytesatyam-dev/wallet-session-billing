from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q


class ConsultationSession(models.Model):
    class Status(models.TextChoices):
        UNASSIGNED = "unassigned"
        ASSIGNED = "assigned"
        ACCEPTED = "accepted_by_provider"
        IN_PROGRESS = "in_progress"
        COMPLETED = "completed"
        CANCELLED = "cancelled"

    class EndedBy(models.TextChoices):
        USER = "USER"
        PROVIDER = "PROVIDER"
        SYSTEM = "SYSTEM"

    class EndReason(models.TextChoices):
        INSUFFICIENT_BALANCE = "insufficient_balance", "Insufficient Balance"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sessions_as_user")
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT,
        related_name="sessions_as_provider",
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.UNASSIGNED)
    per_minute_cost = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    talk_seconds = models.PositiveIntegerField(null=True, blank=True)  # set on completion only
    billed_minutes = models.PositiveIntegerField(default=0)
    billed_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    ended_by = models.CharField(max_length=10, choices=EndedBy.choices, blank=True, default="")
    end_reason = models.CharField(max_length=30, choices=EndReason.choices, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user"], condition=Q(status="in_progress"), name="one_active_session_per_user"
            ),
        ]


class BillingCharge(models.Model):
    session = models.ForeignKey(ConsultationSession, on_delete=models.CASCADE, related_name="charges")
    minute_index = models.PositiveIntegerField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["session", "minute_index"], name="unique_charge_per_minute"),
        ]
