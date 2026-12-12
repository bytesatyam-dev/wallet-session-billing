from django.db import IntegrityError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from common.errors import DomainError


def api_exception_handler(exc, context):
    """Uniform {"error": code, "detail": message} bodies for domain errors."""
    if isinstance(exc, DomainError):
        return Response({"error": exc.code, "detail": str(exc)}, status=exc.status_code)
    if isinstance(exc, IntegrityError):
        return Response(
            {"error": "conflict", "detail": "Request conflicts with current state."}, status=400
        )
    response = exception_handler(exc, context)
    if response is not None and not (
        isinstance(response.data, dict) and "error" in response.data
    ):
        response.data = {"error": "request_error", "detail": response.data}
    return response
