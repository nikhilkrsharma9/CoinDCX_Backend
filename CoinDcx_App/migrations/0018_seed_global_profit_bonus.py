from django.db import migrations

def seed_global_profit_bonus(apps, schema_editor):
    SystemSetting = apps.get_model('CoinDcx_App', 'SystemSetting')
    SystemSetting.objects.get_or_create(
        key="TRADE_PROFIT_BONUS",
        defaults={
            "value": "0.00",
            "description": "Global default bonus percentage added to all positive trade profits. Individual user overrides take precedence if set."
        }
    )

def remove_global_profit_bonus(apps, schema_editor):
    SystemSetting = apps.get_model('CoinDcx_App', 'SystemSetting')
    SystemSetting.objects.filter(key="TRADE_PROFIT_BONUS").delete()

class Migration(migrations.Migration):
    dependencies = [
        ('CoinDcx_App', '0017_profile_trade_profit_bonus_percentage'),
    ]

    operations = [
        migrations.RunPython(seed_global_profit_bonus, remove_global_profit_bonus),
    ]
