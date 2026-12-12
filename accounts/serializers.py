from decimal import Decimal

from django.db import transaction
from rest_framework import serializers

from wallet.models import Wallet

from .models import ProviderProfile, User


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=6)
    role = serializers.ChoiceField(choices=User.Role.choices, default=User.Role.USER)
    per_minute_rate = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=Decimal("0.01")
    )

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Username already taken.")
        return value

    @transaction.atomic
    def create(self, data):
        user = User.objects.create_user(
            username=data["username"], password=data["password"], role=data["role"]
        )
        Wallet.objects.create(user=user)
        if user.role == User.Role.PROVIDER:
            ProviderProfile.objects.create(
                user=user, per_minute_rate=data.get("per_minute_rate", Decimal("50.00"))
            )
        return user
