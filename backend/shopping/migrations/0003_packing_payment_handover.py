from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("shopping","0002_order_processing"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[\n        migrations.AlterField(model_name="customerorder",name="status",field=models.CharField(choices=[("PENDING","Pending shop confirmation"),("ACCEPTED","Accepted"),("REJECTED","Rejected"),("PROCESSING","Processing"),("PACKED","Packed"),("READY_FOR_HANDOVER","Ready for handover"),("HANDED_OVER","Handed over to customer"),("PARCEL_RECEIVED","Parcel received"),("COMPLETED","Completed"),("CANCELLED","Cancelled")],db_index=True,default="PENDING",max_length=24)),
        migrations.AddField(model_name="orderitem",name="packed_checked_at",field=models.DateTimeField(blank=True,null=True)),
        migrations.AddField(model_name="orderitem",name="packed_checked_by",field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="packed_order_items",to=settings.AUTH_USER_MODEL)),
        migrations.CreateModel(name="PaymentRecord",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("amount",models.DecimalField(decimal_places=2,max_digits=12)),
            ("method",models.CharField(choices=[("CASH","Cash"),("UPI","UPI")],max_length=8)),
            ("reference",models.CharField(blank=True,max_length=120)),
            ("idempotency_key",models.CharField(max_length=80,unique=True)),
            ("status",models.CharField(choices=[("PENDING","Pending verification"),("VERIFIED","Verified"),("REJECTED","Rejected")],db_index=True,default="PENDING",max_length=10)),
            ("verification_note",models.CharField(blank=True,max_length=500)),
            ("submitted_at",models.DateTimeField(auto_now_add=True)),
            ("verified_at",models.DateTimeField(blank=True,null=True)),
            ("order",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="payments",to="shopping.customerorder")),
            ("submitted_by",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="submitted_shopconnect_payments",to=settings.AUTH_USER_MODEL)),
            ("verified_by",models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="verified_shopconnect_payments",to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["submitted_at","id"]}),
        migrations.AddConstraint(model_name="paymentrecord",constraint=models.CheckConstraint(condition=models.Q(("amount__gt",0)),name="payment_amount_positive")),
    ]
