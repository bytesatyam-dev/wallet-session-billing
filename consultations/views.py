from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsClient

from . import services
from .serializers import AssignSerializer, SessionSerializer


def _out(session, status=200):
    return Response(SessionSerializer(session).data, status=status)


class SessionCreateView(APIView):
    permission_classes = [IsClient]

    def post(self, request):
        return _out(services.create_session(request.user), 201)


class SessionDetailView(APIView):
    def get(self, request, pk):
        return _out(services.get_visible(pk, request.user))


class AssignView(APIView):
    permission_classes = [IsClient]

    def post(self, request, pk):
        ser = AssignSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        return _out(services.assign(pk, request.user, ser.validated_data["provider_id"]))


class AcceptView(APIView):
    def post(self, request, pk):
        return _out(services.accept(pk, request.user))


class StartView(APIView):
    def post(self, request, pk):
        return _out(services.start(pk, request.user))


class EndView(APIView):
    def post(self, request, pk):
        return _out(services.end(pk, request.user))


class CancelView(APIView):
    def post(self, request, pk):
        return _out(services.cancel(pk, request.user))


class BillView(APIView):
    def post(self, request, pk):
        return _out(services.bill(pk, request.user))
