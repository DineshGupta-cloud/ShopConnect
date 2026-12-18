from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("shops", "0001_initial")]
    operations = [
        migrations.AddConstraint(
            model_name="customerinvitation",
            constraint=models.UniqueConstraint(
                fields=("email", "status"),
                name="unique_customer_invitation_email_status",
            ),
        ),
    ]
