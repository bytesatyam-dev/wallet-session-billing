from rest_framework.permissions import BasePermission

from .models import User


class IsClient(BasePermission):
    message = "Only users (clients) may do this."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == User.Role.USER)


class IsProvider(BasePermission):
    message = "Only providers may do this."

    def has_permission(self, request, view):
        return bool(request.user.is_authenticated and request.user.role == User.Role.PROVIDER)
