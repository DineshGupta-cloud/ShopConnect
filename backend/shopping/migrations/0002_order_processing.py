import django.conf
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(django.conf.settings.AUTH_USER_MODEL),
        ("catalogue", "0002_decimal_inventory_quantities"),
        ("shopping", "0001_initial"),
    ]

    operations = [
        migrations.AddField(model_name="customerorder", name="processing_started_at",
            field=models.DateTimeField(blank=True, null=True)),
        migrations.AddField(model_name="customerorder", name="version",
            field=models.PositiveIntegerField(default=1)),
        migrations.AddField(model_name="orderitem", name="fulfilment_quantity",
            field=models.DecimalField(blank=True, decimal_places=3, max_digits=10, null=True)),
        migrations.AddField(model_name="orderitem", name="fulfilment_unit_price",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=10, null=True)),
        migrations.AddField(model_name="orderitem", name="fulfilment_product",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name="fulfilment_order_items", to="catalogue.product")),
        migrations.CreateModel(name="OrderAmendment", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("changes", models.JSONField()),
            ("status", models.CharField(choices=[("PENDING", "Pending shopkeeper decision"), ("APPROVED", "Approved"), ("REJECTED", "Rejected")], db_index=True, default="PENDING", max_length=12)),
            ("decision_note", models.CharField(blank=True, max_length=500)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("decided_at", models.DateTimeField(blank=True, null=True)),
            ("decided_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="decided_order_amendments", to=django.conf.settings.AUTH_USER_MODEL)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="amendments", to="shopping.customerorder")),
            ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=django.conf.settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="OrderEvent", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("event_type", models.CharField(db_index=True, max_length=40)),
            ("from_status", models.CharField(blank=True, max_length=24)),
            ("to_status", models.CharField(blank=True, max_length=24)),
            ("details", models.JSONField(blank=True, default=dict)),
            ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=django.conf.settings.AUTH_USER_MODEL)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="events", to="shopping.customerorder")),
        ], options={"ordering": ["created_at", "id"]}),
        migrations.CreateModel(name="StockReservation", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("quantity", models.DecimalField(decimal_places=3, max_digits=10)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_reservations", to="shopping.customerorder")),
            ("order_item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="stock_reservations", to="shopping.orderitem")),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="order_reservations", to="catalogue.product")),
        ]),
        migrations.AddConstraint(model_name="stockreservation",
            constraint=models.UniqueConstraint(fields=("order_item",), name="unique_stock_reservation_per_order_item")),
    ]
