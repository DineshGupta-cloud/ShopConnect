from rest_framework.permissions import BasePermission

from accounts.models import AccountProfile


class IsShopkeeper(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and AccountProfile.objects.filter(user=request.user, role=AccountProfile.Role.SHOPKEEPER).exists()
        )


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and AccountProfile.objects.filter(user=request.user, role=AccountProfile.Role.CUSTOMER).exists()
        )


class IsPlatformAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(
            request.user and request.user.is_authenticated
            and (request.user.is_superuser or AccountProfile.objects.filter(
                user=request.user, role=AccountProfile.Role.ADMIN
            ).exists())
        )
