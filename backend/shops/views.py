from datetime import timedelta

from django.core.mail import send_mail
from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CustomerInvitation, CustomerMembership, Shop
from .permissions import IsPlatformAdmin, IsShopkeeper
from .serializers import InvitationSerializer, ShopSerializer


class MyShopView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def get(self, request):
        shop = Shop.objects.filter(owner=request.user).first()
        if not shop:
            return Response({"code": "SHOP_NOT_FOUND"}, status=404)
        return Response(ShopSerializer(shop).data)


class InviteCustomerView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]
    serializer_class = InvitationSerializer

    def get_queryset(self):
        return CustomerInvitation.objects.filter(shop__owner=self.request.user)

    def get(self, request):
        return Response(self.get_serializer(self.get_queryset(), many=True).data)

    def post(self, request):
        shop = Shop.objects.filter(owner=request.user).first()
        if not shop:
            return Response({"code": "SHOP_NOT_FOUND"}, status=404)
        if not shop.is_approved:
            return Response({"code": "SHOP_NOT_APPROVED"}, status=403)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip().lower()
        if CustomerMembership.objects.filter(user__email__iexact=email).exists():
            return Response({"code": "CUSTOMER_ALREADY_LINKED"}, status=409)
        if CustomerInvitation.objects.filter(
            email__iexact=email, status=CustomerInvitation.Status.ACCEPTED
        ).exists():
            return Response({"code": "CUSTOMER_ALREADY_LINKED"}, status=409)
        if CustomerInvitation.objects.filter(
            email__iexact=email, status=CustomerInvitation.Status.PENDING
        ).exclude(shop=shop).exists():
            return Response({"code": "CUSTOMER_INVITED_TO_ANOTHER_SHOP"}, status=409)

        invitation, created = CustomerInvitation.objects.get_or_create(
            shop=shop, email=email, status=CustomerInvitation.Status.PENDING,
            defaults={"invited_by": request.user, "expires_at": timezone.now() + timedelta(days=7)}
        )
        if not created and invitation.expires_at <= timezone.now():
            invitation.expires_at = timezone.now() + timedelta(days=7)
            invitation.save(update_fields=["expires_at"])
        send_mail(
            "You are invited to ShopConnect",
            f"{shop.name} invited you. Sign in using {email} and request an email OTP.",
            None, [email], fail_silently=False
        )
        return Response(InvitationSerializer(invitation).data, status=201 if created else 200)


class PendingShopsView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]
    serializer_class = ShopSerializer
    queryset = Shop.objects.filter(status=Shop.Status.PENDING).select_related("owner").order_by("created_at")


class ReviewShopView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsPlatformAdmin]

    def post(self, request, pk):
        action = request.data.get("action")
        note = str(request.data.get("note", "")).strip()
        if action not in ("approve", "reject"):
            return Response({"code": "INVALID_REVIEW_ACTION"}, status=400)
        if action == "reject" and not note:
            return Response({"code": "REJECTION_REASON_REQUIRED"}, status=400)
        from django.db import transaction
        with transaction.atomic():
            try:
                shop = Shop.objects.select_for_update().get(pk=pk)
            except Shop.DoesNotExist:
                return Response({"code": "SHOP_NOT_FOUND"}, status=404)
            if shop.status != Shop.Status.PENDING:
                return Response({"code": "SHOP_NOT_PENDING"}, status=409)
            shop.status = Shop.Status.APPROVED if action == "approve" else Shop.Status.REJECTED
            shop.review_note = note
            shop.reviewed_by = request.user
            shop.reviewed_at = timezone.now()
            shop.save(update_fields=["status", "review_note", "reviewed_by", "reviewed_at", "updated_at"])
        send_mail(
            f"ShopConnect shop {shop.status.lower()}",
            f"Your shop {shop.name} review status is {shop.status}. {note}",
            None, [shop.owner.email], fail_silently=True
        )
        return Response(ShopSerializer(shop).data)
