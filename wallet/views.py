from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClient

from . import services
from .models import Wallet
from .serializers import (
    CallbackSerializer,
    RechargeCreateSerializer,
    RechargeSerializer,
    TransactionSerializer,
    WalletSerializer,
)


class WalletView(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        return Response(WalletSerializer(Wallet.objects.get(user=request.user)).data)


class TransactionListView(APIView):
    permission_classes = [IsClient]

    def get(self, request):
        wallet = Wallet.objects.get(user=request.user)
        return Response(TransactionSerializer(wallet.transactions.all()[:100], many=True).data)


class RechargeView(APIView):
    permission_classes = [IsClient]

    def post(self, request):
        ser = RechargeCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        recharge = services.initiate_recharge(request.user, ser.validated_data["amount"])
        return Response(RechargeSerializer(recharge).data, status=201)


class RechargeCallbackView(APIView):
    """Mock payment-gateway webhook. Unauthenticated, like a real one (a real one verifies a signature)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        ser = CallbackSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        recharge = services.complete_recharge(
            ser.validated_data["reference"], ser.validated_data["status"]
        )
        return Response(RechargeSerializer(recharge).data)
