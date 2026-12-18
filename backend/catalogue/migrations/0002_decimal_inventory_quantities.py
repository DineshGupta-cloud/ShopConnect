from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("catalogue", "0001_initial")]

    operations = [
        migrations.AlterField(
            model_name="product", name="stock_quantity",
            field=models.DecimalField(decimal_places=3, default=0, max_digits=12),
        ),
        migrations.AlterField(
            model_name="stockadjustment", name="delta",
            field=models.DecimalField(decimal_places=3, help_text="Positive adds stock; negative removes stock.", max_digits=12),
        ),
        migrations.AlterField(
            model_name="stockadjustment", name="quantity_after",
            field=models.DecimalField(decimal_places=3, max_digits=12),
        ),
    ]
