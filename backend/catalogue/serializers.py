from decimal import Decimal
from rest_framework import serializers
from .models import Product, StockAdjustment


class ProductSerializer(serializers.ModelSerializer):
    shop_name = serializers.CharField(source="shop.name", read_only=True)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ["id", "shop", "shop_name", "sku", "name", "description", "category", "unit",
                  "price", "stock_quantity", "in_stock", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "shop", "shop_name", "stock_quantity", "in_stock", "created_at", "updated_at"]

    def get_in_stock(self, obj):
        return obj.stock_quantity > 0


class ProductWriteSerializer(serializers.ModelSerializer):
    sku = serializers.RegexField(regex=r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$")

    class Meta:
        model = Product
        fields = ["sku", "name", "description", "category", "unit", "price", "is_active"]

    def validate_sku(self, value):
        return value.strip().upper()

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Product name must contain at least 2 characters.")
        return value

    def validate_price(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError("Price must be greater than zero.")
        return value

    def validate_unit(self, value):
        value = value.strip().lower()
        if not value or len(value) > 32:
            raise serializers.ValidationError("Enter a valid unit, such as piece, kg or litre.")
        return value

    def validate(self, attrs):
        shop = self.context.get("shop") or getattr(self.instance, "shop", None)
        sku = attrs.get("sku", getattr(self.instance, "sku", None))
        if shop and sku:
            existing = Product.objects.filter(shop=shop, sku=sku)
            if self.instance:
                existing = existing.exclude(pk=self.instance.pk)
            if existing.exists():
                raise serializers.ValidationError({"sku": "This SKU is already used in your shop."})
        return attrs


class StockAdjustmentInputSerializer(serializers.Serializer):
    delta = serializers.IntegerField(min_value=-1000000, max_value=1000000)
    reason = serializers.CharField(min_length=5, max_length=250, trim_whitespace=True)

    def validate_delta(self, value):
        if value == 0:
            raise serializers.ValidationError("Adjustment quantity cannot be zero.")
        return value


class StockAdjustmentSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    adjusted_by_email = serializers.EmailField(source="adjusted_by.email", read_only=True)

    class Meta:
        model = StockAdjustment
        fields = ["id", "product", "product_name", "sku", "delta", "quantity_after",
                  "reason", "adjusted_by_email", "created_at"]
