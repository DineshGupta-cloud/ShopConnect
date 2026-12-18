import uuid

from rest_framework import serializers

from .models import OTPChallenge
from .services import request_otp, verify_otp


class OTPRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    purpose = serializers.ChoiceField(choices=OTPChallenge.Purpose.choices, default="LOGIN")

    def create(self, validated_data):
        request = self.context["request"]
        ok, result = request_otp(
            validated_data["email"], validated_data["purpose"],
            request.META.get("REMOTE_ADDR")
        )
        if not ok:
            raise serializers.ValidationError({"code": result})
        # Unknown addresses and cooldown requests receive an opaque non-existent ID
        # so the request response does not disclose whether an account is eligible.
        challenge_id = result if result != "ACCEPTED" else str(uuid.uuid4())
        return {"accepted": True, "challenge_id": challenge_id}


class OTPVerifySerializer(serializers.Serializer):
    challenge_id = serializers.UUIDField()
    code = serializers.RegexField(r"^\d{6}$")

    def create(self, validated_data):
        result, error = verify_otp(validated_data["challenge_id"], validated_data["code"])
        if error:
            raise serializers.ValidationError({"code": error})
        return result


class ShopRegistrationSerializer(serializers.Serializer):
    signup_token = serializers.CharField()
    shop_name = serializers.CharField(max_length=180)
    owner_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20)
    address = serializers.CharField()
    pin_code = serializers.RegexField(r"^\d{6}$")

    def create(self, validated_data):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.hashers import check_password
        from django.db import transaction
        from django.utils import timezone
        from accounts.models import AccountProfile, EmailVerificationGrant
        from shops.models import Shop

        with transaction.atomic():
            grants = EmailVerificationGrant.objects.select_for_update().filter(
                purpose=EmailVerificationGrant.Purpose.SHOPKEEPER_SIGNUP,
                consumed_at__isnull=True, expires_at__gt=timezone.now()
            )
            grant = next((g for g in grants if check_password(validated_data["signup_token"], g.token_hash)), None)
            if grant is None:
                raise serializers.ValidationError({"code": "INVALID_OR_EXPIRED_SIGNUP_TOKEN"})
            User = get_user_model()
            if User.objects.filter(email__iexact=grant.email).exists():
                raise serializers.ValidationError({"code": "EMAIL_ALREADY_REGISTERED"})
            user = User.objects.create_user(
                username=grant.email.lower(), email=grant.email.lower(),
                first_name=validated_data["owner_name"]
            )
            AccountProfile.objects.create(user=user, role=AccountProfile.Role.SHOPKEEPER)
            shop = Shop.objects.create(
                owner=user, name=validated_data["shop_name"], phone=validated_data["phone"],
                address=validated_data["address"], pin_code=validated_data["pin_code"],
                status=Shop.Status.PENDING
            )
            grant.consumed_at = timezone.now()
            grant.save(update_fields=["consumed_at"])
            return {"shop_id": shop.id, "status": shop.status, "email": user.email}
