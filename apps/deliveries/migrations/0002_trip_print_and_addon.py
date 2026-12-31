from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("deliveries", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="deliverytrip",
            name="full_printed_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="整份收據列印時間"),
        ),
        migrations.AddField(
            model_name="deliverytriporder",
            name="addon_label",
            field=models.CharField(blank=True, default="", max_length=10, verbose_name="加單序號"),
        ),
    ]