from decimal import Decimal

from rest_framework import serializers

from .models import Recharge, Wallet, WalletTransaction


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ["balance"]


class TransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = WalletTransaction
        fields = ["id", "type", "amount", "balance_after", "reference", "created_at"]


class RechargeCreateSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))


class RechargeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recharge
        fields = ["reference", "amount", "status", "created_at", "completed_at"]


class CallbackSerializer(serializers.Serializer):
    reference = serializers.UUIDField()
    status = serializers.ChoiceField(choices=[Recharge.Status.SUCCESS, Recharge.Status.FAILED])
