from django.conf import settings
from django.db import models
from django.db.models import Q


class Product(models.Model):
    shop = models.ForeignKey("shops.Shop", on_delete=models.PROTECT, related_name="products")
    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100, blank=True, db_index=True)
    unit = models.CharField(max_length=32, default="piece")
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock_quantity = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "name"]
        constraints = [
            models.UniqueConstraint(fields=["shop", "sku"], name="unique_product_sku_per_shop"),
            models.CheckConstraint(condition=Q(price__gt=0), name="product_price_positive"),
            models.CheckConstraint(condition=Q(stock_quantity__gte=0), name="product_stock_nonnegative"),
        ]
        indexes = [models.Index(fields=["shop", "is_active", "category"], name="product_shop_active_cat_idx")]

    def __str__(self):
        return f"{self.shop.name}: {self.name} ({self.sku})"


class StockAdjustment(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="stock_adjustments")
    delta = models.DecimalField(max_digits=12, decimal_places=3, help_text="Positive adds stock; negative removes stock.")
    quantity_after = models.DecimalField(max_digits=12, decimal_places=3)
    reason = models.CharField(max_length=250)
    adjusted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="stock_adjustments")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=~Q(delta=0), name="stock_adjustment_delta_nonzero")]

    def __str__(self):
        return f"{self.product.sku}: {self.delta:+} -> {self.quantity_after}"
