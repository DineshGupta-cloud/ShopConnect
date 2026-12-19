import hashlib

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AccountProfile


class PasswordLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    @staticmethod
    def _limit_key(scope, value):
        digest = hashlib.sha256(value.encode()).hexdigest()
        return f"shopconnect:password-login:{scope}:{digest}"

    def _is_limited(self, email, ip):
        return any(
            cache.get(self._limit_key(scope, value), 0) >= 5
            for scope, value in (("email", email), ("ip", ip or "unknown"))
        )

    def _record_failure(self, email, ip):
        for scope, value in (("email", email), ("ip", ip or "unknown")):
            key = self._limit_key(scope, value)
            if cache.add(key, 1, timeout=900):
                continue
            try:
                cache.incr(key)
            except ValueError:
                cache.set(key, 1, timeout=900)

    def _clear_failures(self, email, ip):
        cache.delete_many([
            self._limit_key("email", email),
            self._limit_key("ip", ip or "unknown"),
        ])

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        password = request.data.get("password", "")
        if not email or not password:
            return Response({"code": "EMAIL_AND_PASSWORD_REQUIRED"}, status=status.HTTP_400_BAD_REQUEST)

        ip = request.META.get("REMOTE_ADDR")
        if self._is_limited(email, ip):
            return Response({"code": "PASSWORD_LOGIN_RATE_LIMITED"}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        User = get_user_model()
        candidate = User.objects.filter(email__iexact=email).first()
        user = None if candidate is None else authenticate(
            request, username=candidate.get_username(), password=password
        )
        if user is None or not user.is_active:
            self._record_failure(email, ip)
            return Response({"code": "INVALID_CREDENTIALS"}, status=status.HTTP_401_UNAUTHORIZED)
        self._clear_failures(email, ip)

        default_role = AccountProfile.Role.ADMIN if user.is_staff else AccountProfile.Role.CUSTOMER
        profile, _ = AccountProfile.objects.get_or_create(user=user, defaults={"role": default_role})
        refresh = RefreshToken.for_user(user)
        refresh["role"] = profile.role
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {"id": user.id, "email": user.email, "role": profile.role},
        })


class SetPasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        new_password = request.data.get("new_password", "")
        current_password = request.data.get("current_password", "")
        user = request.user

        if not isinstance(new_password, str) or not new_password:
            return Response({"code": "NEW_PASSWORD_REQUIRED"}, status=status.HTTP_400_BAD_REQUEST)
        if user.has_usable_password() and not check_password(current_password, user.password):
            return Response({"code": "CURRENT_PASSWORD_INVALID"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            return Response({"code": "PASSWORD_TOO_WEAK", "detail": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(new_password)
        user.save(update_fields=["password"])
        return Response({"detail": "Password set successfully."})
