import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from .models import AccountProfile, EmailVerificationGrant, OTPChallenge

OTP_MAX_ATTEMPTS = 5
OTP_COOLDOWN_SECONDS = 60
OTP_WINDOW_SECONDS = 15 * 60
OTP_MAX_REQUESTS_PER_WINDOW = 5


def _rate_limit_key(prefix, value):
    return f"shopconnect:{prefix}:{hashlib.sha256(value.encode()).hexdigest()}"


def _check_request_limit(email, ip):
    return all(
        cache.get(_rate_limit_key(prefix, value), 0) < OTP_MAX_REQUESTS_PER_WINDOW
        for prefix, value in (("email", email.lower()), ("ip", ip or "unknown"))
    )


def _increment_request_limit(email, ip):
    for prefix, value in (("email", email.lower()), ("ip", ip or "unknown")):
        key = _rate_limit_key(prefix, value)
        if cache.add(key, 1, timeout=OTP_WINDOW_SECONDS):
            continue
        try:
            cache.incr(key)
        except ValueError:
            cache.set(key, 1, timeout=OTP_WINDOW_SECONDS)


def request_otp(email, purpose, ip=None):
    email = email.strip().lower()
    if not _check_request_limit(email, ip):
        return False, "RATE_LIMITED"
    _increment_request_limit(email, ip)

    now = timezone.now()
    recent = OTPChallenge.objects.filter(
        email=email, purpose=purpose, consumed_at__isnull=True,
        expires_at__gt=now, created_at__gte=now - timedelta(seconds=OTP_COOLDOWN_SECONDS)
    ).order_by("-created_at").first()
    if recent:
        return True, str(recent.id)

    from shops.models import CustomerInvitation, CustomerMembership, Shop
    eligible = False
    if purpose == OTPChallenge.Purpose.LOGIN:
        User = get_user_model()
        eligible = (
            CustomerInvitation.objects.filter(
                email=email, status=CustomerInvitation.Status.PENDING,
                expires_at__gt=now, shop__status=Shop.Status.APPROVED
            ).exists()
            or CustomerMembership.objects.filter(user__email__iexact=email).exists()
            or Shop.objects.filter(owner__email__iexact=email).exists()
            or User.objects.filter(email__iexact=email, is_staff=True).exists()
        )
    elif purpose == OTPChallenge.Purpose.SHOPKEEPER_SIGNUP:
        eligible = not get_user_model().objects.filter(email__iexact=email).exists()

    if not eligible:
        return True, "ACCEPTED"

    raw_code = f"{secrets.randbelow(1_000_000):06d}"
    OTPChallenge.objects.filter(email=email, purpose=purpose, consumed_at__isnull=True).update(consumed_at=now)
    challenge = OTPChallenge.objects.create(
        email=email, purpose=purpose, code_hash=make_password(raw_code),
        expires_at=OTPChallenge.expiry_time(), request_ip=ip
    )
    try:
        send_mail(
            subject="Your ShopConnect verification code",
            message=f"Your ShopConnect code is {raw_code}. It expires in 5 minutes. Do not share it.",
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[email],
            fail_silently=False,
        )
    except Exception:
        challenge.delete()
        raise
    return True, str(challenge.id)


def verify_otp(challenge_id, raw_code):
    with transaction.atomic():
        try:
            challenge = OTPChallenge.objects.select_for_update().get(id=challenge_id)
        except (OTPChallenge.DoesNotExist, ValueError):
            return None, "INVALID_CODE"

        if challenge.consumed_at or challenge.is_expired:
            return None, "OTP_EXPIRED"
        if challenge.attempts >= OTP_MAX_ATTEMPTS:
            return None, "OTP_ATTEMPTS_EXCEEDED"
        if not check_password(raw_code, challenge.code_hash):
            challenge.attempts += 1
            challenge.save(update_fields=["attempts"])
            return None, "INVALID_CODE"

        challenge.consumed_at = timezone.now()
        challenge.save(update_fields=["consumed_at"])

        if challenge.purpose == OTPChallenge.Purpose.SHOPKEEPER_SIGNUP:
            token = secrets.token_urlsafe(32)
            EmailVerificationGrant.objects.create(
                email=challenge.email, token_hash=make_password(token),
                purpose=EmailVerificationGrant.Purpose.SHOPKEEPER_SIGNUP,
                expires_at=timezone.now() + timedelta(minutes=10),
            )
            return {"signup_token": token, "email": challenge.email}, None

        from shops.models import CustomerInvitation, CustomerMembership, Shop
        User = get_user_model()
        user = User.objects.filter(email__iexact=challenge.email).first()
        if user is not None and not user.is_active:
            return None, "ACCOUNT_DISABLED"
        invitation = CustomerInvitation.objects.filter(
            email=challenge.email, status=CustomerInvitation.Status.PENDING,
            expires_at__gt=timezone.now(), shop__status=Shop.Status.APPROVED
        ).select_related("shop").first()

        if user is None:
            if invitation is None:
                return None, "INVITATION_REQUIRED"
            user = User.objects.create_user(
                username=challenge.email, email=challenge.email, is_active=True
            )
            AccountProfile.objects.create(user=user, role=AccountProfile.Role.CUSTOMER)
            CustomerMembership.objects.create(user=user, shop=invitation.shop)
            invitation.status = CustomerInvitation.Status.ACCEPTED
            invitation.save(update_fields=["status"])
        else:
            profile = AccountProfile.objects.filter(user=user).first()
            if profile is None:
                default_role = AccountProfile.Role.ADMIN if user.is_staff else AccountProfile.Role.CUSTOMER
                profile = AccountProfile.objects.create(user=user, role=default_role)
            if profile.role == AccountProfile.Role.CUSTOMER and not CustomerMembership.objects.filter(user=user).exists():
                if invitation is None:
                    return None, "INVITATION_REQUIRED"
                CustomerMembership.objects.create(user=user, shop=invitation.shop)
                invitation.status = CustomerInvitation.Status.ACCEPTED
                invitation.save(update_fields=["status"])
            elif profile.role == AccountProfile.Role.CUSTOMER and invitation is not None:
                membership = CustomerMembership.objects.get(user=user)
                if membership.shop_id != invitation.shop_id:
                    return None, "CUSTOMER_ALREADY_LINKED_TO_ANOTHER_SHOP"

        profile = AccountProfile.objects.get(user=user)
        refresh = RefreshToken.for_user(user)
        refresh["role"] = profile.role
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {"id": user.id, "email": user.email, "role": profile.role},
        }, None
