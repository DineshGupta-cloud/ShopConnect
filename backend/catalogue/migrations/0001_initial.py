import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("shops", "0002_one_pending_invitation_per_email"),
    ]
    operations = [
        migrations.CreateModel(
            name="Product",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sku", models.CharField(max_length=64)),
                ("name", models.CharField(max_length=180)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(blank=True, db_index=True, max_length=100)),
                ("unit", models.CharField(default="piece", max_length=32)),
                ("price", models.DecimalField(decimal_places=2, max_digits=10)),
                ("stock_quantity", models.PositiveIntegerField(default=0)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("shop", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="products", to="shops.shop")),
            ],
            options={"ordering": ["category", "name"]},
        ),
        migrations.CreateModel(
            name="StockAdjustment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("delta", models.IntegerField(help_text="Positive adds stock; negative removes stock.")),
                ("quantity_after", models.PositiveIntegerField()),
                ("reason", models.CharField(max_length=250)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("adjusted_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_adjustments", to=settings.AUTH_USER_MODEL)),
                ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_adjustments", to="catalogue.product")),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.AddConstraint(model_name="product", constraint=models.UniqueConstraint(fields=("shop", "sku"), name="unique_product_sku_per_shop")),
        migrations.AddConstraint(model_name="product", constraint=models.CheckConstraint(condition=models.Q(("price__gt", 0)), name="product_price_positive")),
        migrations.AddConstraint(model_name="product", constraint=models.CheckConstraint(condition=models.Q(("stock_quantity__gte", 0)), name="product_stock_nonnegative")),
        migrations.AddIndex(model_name="product", index=models.Index(fields=["shop", "is_active", "category"], name="product_shop_active_cat_idx")),
        migrations.AddConstraint(model_name="stockadjustment", constraint=models.CheckConstraint(condition=models.Q(("delta", 0), _negated=True), name="stock_adjustment_delta_nonzero")),
    ]
