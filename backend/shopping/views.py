from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from catalogue.models import Product
from shops.models import CustomerMembership, Shop
from shops.permissions import IsCustomer, IsShopkeeper
from .models import CustomerOrder, ShoppingList, ShoppingListItem
from .serializers import (
    CustomerOrderSerializer, ShoppingListCreateSerializer, ShoppingListItemQuantitySerializer,
    ShoppingListItemSerializer, ShoppingListItemWriteSerializer, ShoppingListSerializer,
)
from .services import submit_shopping_list


def customer_membership(user):
    return CustomerMembership.objects.select_related("shop").filter(
        user=user, shop__status=Shop.Status.APPROVED
    ).first()


class ShoppingListListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get(self, request):
        queryset = ShoppingList.objects.filter(customer=request.user).prefetch_related(
            "items__product"
        ).order_by("-updated_at", "-id")
        return Response(ShoppingListSerializer(queryset, many=True).data)

    def post(self, request):
        serializer = ShoppingListCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = customer_membership(request.user)
        if not membership:
            return Response({"code": "ACTIVE_SHOP_MEMBERSHIP_REQUIRED"}, status=403)
        with transaction.atomic():
            # Serialize concurrent list creation for this customer.
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            active_count = ShoppingList.objects.filter(
                customer=request.user, status=ShoppingList.Status.ACTIVE
            ).count()
            if active_count >= 2:
                return Response({
                    "code": "ACTIVE_LIST_LIMIT_REACHED",
                    "detail": "A customer can have at most two active shopping lists.",
                }, status=409)
            shopping_list = ShoppingList.objects.create(
                customer=request.user, shop=membership.shop, title=serializer.validated_data["title"]
            )
        return Response(ShoppingListSerializer(shopping_list).data, status=201)


class ShoppingListDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_list(self, request, pk, lock=False):
        queryset = ShoppingList.objects.filter(customer=request.user, pk=pk)
        if lock:
            queryset = queryset.select_for_update()
        return get_object_or_404(queryset)

    def get(self, request, pk):
        shopping_list = self.get_list(request, pk)
        return Response(ShoppingListSerializer(shopping_list).data)

    def patch(self, request, pk):
        shopping_list = self.get_list(request, pk)
        if shopping_list.status != ShoppingList.Status.ACTIVE:
            return Response({"code": "SHOPPING_LIST_NOT_ACTIVE"}, status=409)
        serializer = ShoppingListCreateSerializer(shopping_list, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ShoppingListSerializer(shopping_list).data)

    def delete(self, request, pk):
        shopping_list = self.get_list(request, pk)
        if shopping_list.status != ShoppingList.Status.ACTIVE:
            return Response({"code": "SHOPPING_LIST_NOT_ACTIVE"}, status=409)
        shopping_list.status = ShoppingList.Status.ARCHIVED
        shopping_list.save(update_fields=["status", "updated_at"])
        return Response(status=204)


class ShoppingListItemCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        serializer = ShoppingListItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shopping_list = get_object_or_404(
            ShoppingList, pk=pk, customer=request.user, status=ShoppingList.Status.ACTIVE
        )
        membership = customer_membership(request.user)
        if not membership or membership.shop_id != shopping_list.shop_id:
            return Response({"code": "ACTIVE_SHOP_MEMBERSHIP_REQUIRED"}, status=403)
        product = Product.objects.filter(
            pk=serializer.validated_data["product"], shop=shopping_list.shop, is_active=True
        ).first()
        if not product:
            return Response({"code": "PRODUCT_NOT_AVAILABLE"}, status=404)
        item, created = ShoppingListItem.objects.update_or_create(
            shopping_list=shopping_list,
            product=product,
            defaults={"quantity": serializer.validated_data["quantity"]},
        )
        shopping_list.save(update_fields=["updated_at"])
        return Response(ShoppingListItemSerializer(item).data, status=201 if created else 200)


class ShoppingListItemDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def get_item(self, request, list_pk, item_pk):
        return get_object_or_404(
            ShoppingListItem.objects.select_related("product", "shopping_list"),
            pk=item_pk, shopping_list_id=list_pk, shopping_list__customer=request.user,
            shopping_list__status=ShoppingList.Status.ACTIVE,
        )

    def patch(self, request, list_pk, item_pk):
        item = self.get_item(request, list_pk, item_pk)
        serializer = ShoppingListItemQuantitySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item.quantity = serializer.validated_data["quantity"]
        item.save(update_fields=["quantity", "updated_at"])
        item.shopping_list.save(update_fields=["updated_at"])
        return Response(ShoppingListItemSerializer(item).data)

    def delete(self, request, list_pk, item_pk):
        item = self.get_item(request, list_pk, item_pk)
        item.delete()
        return Response(status=204)


class SubmitShoppingListView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]

    def post(self, request, pk):
        try:
            order = submit_shopping_list(customer=request.user, shopping_list_id=pk)
        except Exception as exc:
            from rest_framework.exceptions import APIException
            if isinstance(exc, APIException):
                raise
            raise
        return Response(CustomerOrderSerializer(order).data, status=201)


class CustomerOrderListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        return CustomerOrder.objects.filter(customer=self.request.user).select_related(
            "customer", "shop"
        ).prefetch_related("items")


class CustomerOrderDetailView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        return CustomerOrder.objects.filter(customer=self.request.user).select_related(
            "customer", "shop"
        ).prefetch_related("items")


class ShopOrderListView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]
    serializer_class = CustomerOrderSerializer

    def get_queryset(self):
        shop = Shop.objects.filter(owner=self.request.user, status=Shop.Status.APPROVED).first()
        if not shop:
            return CustomerOrder.objects.none()
        queryset = CustomerOrder.objects.filter(shop=shop).select_related(
            "customer", "shop"
        ).prefetch_related("items")
        status_filter = self.request.query_params.get("status")
        if status_filter in CustomerOrder.Status.values:
            queryset = queryset.filter(status=status_filter)
        return queryset
