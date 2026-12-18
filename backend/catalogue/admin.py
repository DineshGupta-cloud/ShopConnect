from django.contrib import admin
from .models import Product, StockAdjustment


class StockAdjustmentInline(admin.TabularInline):
    model = StockAdjustment
    extra = 0
    can_delete = False
    readonly_fields = [field.name for field in StockAdjustment._meta.fields]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "shop", "price", "stock_quantity", "is_active")
    list_filter = ("is_active", "category")
    search_fields = ("name", "sku", "shop__name")
    readonly_fields = ("stock_quantity", "created_at", "updated_at")
    inlines = [StockAdjustmentInline]


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("product", "delta", "quantity_after", "adjusted_by", "created_at")
    readonly_fields = [field.name for field in StockAdjustment._meta.fields]
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
