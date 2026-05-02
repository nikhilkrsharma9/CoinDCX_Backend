from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("CoinDcx_App", "0014_order_requested_quantity_order_reserved_margin_and_more"),
    ]

    operations = [
        migrations.AlterField(
            model_name="position",
            name="realized_pnl",
            field=models.DecimalField(decimal_places=12, default=0, max_digits=24),
        ),
    ]
