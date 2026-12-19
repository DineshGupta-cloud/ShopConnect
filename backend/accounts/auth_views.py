from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AccountProfile


class PasswordLoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        password = request.data.get("password", "")
        if not email or not password:
            return Response({"code": "EMAIL_AND_PASSWORD_REQUIRED"}, status=status.HTTP_400_BAD_REQUEST)

        User = get_user_model()
        candidate = User.objects.filter(email__iexact=email).first()
        if candidate is None:
            return Response({"code": "INVALID_CREDENTIALS"}, status=status.HTTP_401_UNAUTHORIZED)
        user = authenticate(request, username=candidate.get_username(), password=password)
        if user is None or not user.is_active:
            return Response({"code": "INVALID_CREDENTIALS"}, status=status.HTTP_401_UNAUTHORIZED)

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
