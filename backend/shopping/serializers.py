from rest_framework import serializers

from catalogue.models import Product
from .models import CustomerOrder, OrderItem, ShoppingList, ShoppingListItem


class ShoppingListItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    unit = serializers.CharField(source="product.unit", read_only=True)
    current_unit_price = serializers.DecimalField(source="product.price", max_digits=10, decimal_places=2, read_only=True)
    in_stock = serializers.SerializerMethodField()

    class Meta:
        model = ShoppingListItem
        fields = ["id", "product", "product_name", "sku", "unit", "quantity", "current_unit_price", "in_stock"]
        read_only_fields = fields

    def get_in_stock(self, obj):
        return obj.product.stock_quantity > 0


class ShoppingListSerializer(serializers.ModelSerializer):
    items = ShoppingListItemSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(source="items.count", read_only=True)

    class Meta:
        model = ShoppingList
        fields = ["id", "shop", "title", "status", "item_count", "items", "created_at", "updated_at"]
        read_only_fields = ["id", "shop", "status", "item_count", "items", "created_at", "updated_at"]


class ShoppingListCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShoppingList
        fields = ["title"]

    def validate_title(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("List title must contain at least 2 characters.")
        return value


class ShoppingListItemWriteSerializer(serializers.Serializer):
    product = serializers.IntegerField(min_value=1)
    quantity = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0.001)


class ShoppingListItemQuantitySerializer(serializers.Serializer):
    quantity = serializers.DecimalField(max_digits=10, decimal_places=3, min_value=0.001)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "sku", "unit", "quantity", "unit_price", "line_total", "fulfilment_quantity", "fulfilment_product", "fulfilment_unit_price"]


class CustomerOrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    customer_email = serializers.EmailField(source="customer.email", read_only=True)
    shop_name = serializers.CharField(source="shop.name", read_only=True)

    class Meta:
        model = CustomerOrder
        fields = ["id", "order_number", "customer", "customer_email", "shop", "shop_name",
                  "status", "subtotal", "items", "created_at", "updated_at"]
        read_only_fields = fields
