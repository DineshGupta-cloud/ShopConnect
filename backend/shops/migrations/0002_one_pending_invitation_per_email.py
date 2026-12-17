from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("shops", "0001_initial")]
    operations = [
        migrations.RemoveConstraint(
            model_name="customerinvitation",
            name="unique_pending_shop_invitation",
        ),
        migrations.AddConstraint(
            model_name="customerinvitation",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status", "PENDING")),
                fields=("email",),
                name="unique_pending_customer_invitation_email",
            ),
        ),
    ]
