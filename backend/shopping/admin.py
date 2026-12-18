from django.contrib import admin

from .models import CustomerOrder, OrderItem, ShoppingList, ShoppingListItem


class ShoppingListItemInline(admin.TabularInline):
    model = ShoppingListItem
    extra = 0


@admin.register(ShoppingList)
class ShoppingListAdmin(admin.ModelAdmin):
    list_display = ["id", "title", "customer", "shop", "status", "updated_at"]
    list_filter = ["status", "shop"]
    search_fields = ["title", "customer__email", "shop__name"]
    inlines = [ShoppingListItemInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "product_name", "sku", "unit", "quantity", "unit_price", "line_total"]


@admin.register(CustomerOrder)
class CustomerOrderAdmin(admin.ModelAdmin):
    list_display = ["id", "order_number", "customer", "shop", "status", "subtotal", "created_at"]
    list_filter = ["status", "shop"]
    search_fields = ["order_number", "customer__email", "shop__name"]
    inlines = [OrderItemInline]
    readonly_fields = ["order_number", "customer", "shop", "source_list", "subtotal"]
