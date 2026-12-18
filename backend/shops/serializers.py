from rest_framework import serializers
from .models import CustomerInvitation, Shop


class ShopSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)

    class Meta:
        model = Shop
        fields = ["id", "name", "owner_email", "phone", "address", "pin_code", "status",
                  "review_note", "reviewed_at", "created_at"]
        read_only_fields = ["id", "status", "review_note", "reviewed_at", "created_at"]


class InvitationSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerInvitation
        fields = ["id", "email", "status", "expires_at", "created_at"]
        read_only_fields = ["id", "status", "expires_at", "created_at"]
