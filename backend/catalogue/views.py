from django.db import IntegrityError, transaction
from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from shops.models import CustomerMembership, Shop
from shops.permissions import IsCustomer, IsShopkeeper
from .models import Product, StockAdjustment
from .serializers import ProductSerializer, ProductWriteSerializer, StockAdjustmentInputSerializer, StockAdjustmentSerializer


def owned_approved_shop(user):
    return Shop.objects.filter(owner=user, status=Shop.Status.APPROVED).first()


class ShopProductListCreateView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def get_shop(self):
        shop = owned_approved_shop(self.request.user)
        if not shop:
            return None
        return shop

    def get(self, request):
        shop = self.get_shop()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        queryset = Product.objects.filter(shop=shop).order_by("category", "name")
        category = request.query_params.get("category")
        search = request.query_params.get("search", "").strip()
        active = request.query_params.get("active")
        if category:
            queryset = queryset.filter(category__iexact=category.strip())
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(sku__icontains=search))
        if active in ("true", "false"):
            queryset = queryset.filter(is_active=(active == "true"))
        return Response(ProductSerializer(queryset, many=True).data)

    def post(self, request):
        shop = self.get_shop()
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        serializer = ProductWriteSerializer(data=request.data, context={"shop": shop})
        serializer.is_valid(raise_exception=True)
        try:
            product = serializer.save(shop=shop)
        except IntegrityError:
            return Response({"code": "SKU_ALREADY_EXISTS"}, status=409)
        return Response(ProductSerializer(product).data, status=status.HTTP_201_CREATED)


class ShopProductDetailView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def get_product(self, request, pk):
        shop = owned_approved_shop(request.user)
        if not shop:
            return None, Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        product = Product.objects.filter(shop=shop, pk=pk).first()
        if not product:
            return None, Response({"code": "PRODUCT_NOT_FOUND"}, status=404)
        return product, None

    def get(self, request, pk):
        product, error = self.get_product(request, pk)
        return error or Response(ProductSerializer(product).data)

    def patch(self, request, pk):
        product, error = self.get_product(request, pk)
        if error:
            return error
        serializer = ProductWriteSerializer(product, data=request.data, partial=True, context={"shop": product.shop})
        serializer.is_valid(raise_exception=True)
        try:
            product = serializer.save()
        except IntegrityError:
            return Response({"code": "SKU_ALREADY_EXISTS"}, status=409)
        return Response(ProductSerializer(product).data)


class StockAdjustmentCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]

    def post(self, request, pk):
        serializer = StockAdjustmentInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        shop = owned_approved_shop(request.user)
        if not shop:
            return Response({"code": "APPROVED_SHOP_REQUIRED"}, status=403)
        with transaction.atomic():
            try:
                product = Product.objects.select_for_update().get(pk=pk, shop=shop)
            except Product.DoesNotExist:
                return Response({"code": "PRODUCT_NOT_FOUND"}, status=404)
            next_quantity = product.stock_quantity + serializer.validated_data["delta"]
            if next_quantity < 0:
                return Response({
                    "code": "INSUFFICIENT_STOCK",
                    "current_quantity": product.stock_quantity,
                    "requested_delta": serializer.validated_data["delta"],
                }, status=409)
            product.stock_quantity = next_quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            adjustment = StockAdjustment.objects.create(
                product=product,
                delta=serializer.validated_data["delta"],
                quantity_after=next_quantity,
                reason=serializer.validated_data["reason"],
                adjusted_by=request.user,
            )
        return Response({
            "product": ProductSerializer(product).data,
            "adjustment": StockAdjustmentSerializer(adjustment).data,
        }, status=201)


class ShopStockLedgerView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsShopkeeper]
    serializer_class = StockAdjustmentSerializer

    def get_queryset(self):
        shop = owned_approved_shop(self.request.user)
        if not shop:
            return StockAdjustment.objects.none()
        queryset = StockAdjustment.objects.filter(product__shop=shop).select_related("product", "adjusted_by")
        product_id = self.request.query_params.get("product")
        if product_id and product_id.isdigit():
            queryset = queryset.filter(product_id=int(product_id))
        return queryset[:200]


class CustomerCatalogueView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated, IsCustomer]
    serializer_class = ProductSerializer

    def get_queryset(self):
        membership = CustomerMembership.objects.select_related("shop").filter(
            user=self.request.user, shop__status=Shop.Status.APPROVED
        ).first()
        if not membership:
            return Product.objects.none()
        queryset = Product.objects.filter(shop=membership.shop, is_active=True).order_by("category", "name")
        category = self.request.query_params.get("category")
        search = self.request.query_params.get("search", "").strip()
        in_stock = self.request.query_params.get("in_stock")
        if category:
            queryset = queryset.filter(category__iexact=category.strip())
        if search:
            queryset = queryset.filter(Q(name__icontains=search) | Q(sku__icontains=search))
        if in_stock == "true":
            queryset = queryset.filter(stock_quantity__gt=0)
        return queryset
