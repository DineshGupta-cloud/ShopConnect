from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AccountProfile
from shops.models import CustomerMembership, Shop


class CurrentUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile, _ = AccountProfile.objects.get_or_create(
            user=request.user,
            defaults={"role": AccountProfile.Role.ADMIN if request.user.is_superuser else AccountProfile.Role.CUSTOMER}
        )
        data = {
            "id": request.user.id,
            "email": request.user.email,
            "name": request.user.get_full_name(),
            "role": profile.role,
        }
        if profile.role == AccountProfile.Role.SHOPKEEPER:
            shop = Shop.objects.filter(owner=request.user).first()
            data["shop"] = None if shop is None else {
                "id": shop.id, "name": shop.name, "status": shop.status,
                "review_note": shop.review_note
            }
        elif profile.role == AccountProfile.Role.CUSTOMER:
            membership = CustomerMembership.objects.select_related("shop").filter(user=request.user).first()
            data["shop"] = None if membership is None else {
                "id": membership.shop_id, "name": membership.shop.name,
                "status": membership.shop.status
            }
        return Response(data)
