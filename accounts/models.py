from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = "USER", "User"
        PROVIDER = "PROVIDER", "Provider"

    role = models.CharField(max_length=10, choices=Role.choices, default=Role.USER)


class ProviderProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="provider_profile")
    per_minute_rate = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("50.00"))

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(per_minute_rate__gt=0), name="provider_rate_positive"
            )
        ]
