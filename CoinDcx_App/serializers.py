from decimal import Decimal
from rest_framework import serializers
from CoinDcx_App.constants import (
    DEFAULT_MAX_DIGITS,
    DEFAULT_DECIMAL_PLACES,
    MIN_TRADE_AMOUNT
)

class AddBalanceSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT)


class BaseTradeSerializer(serializers.Serializer):
    def validate(self, attrs):
        capital = attrs.get("capital")
        quantity = attrs.get("quantity")
        if capital is None and quantity is None:
            raise serializers.ValidationError("Either capital or quantity is required.")
        if capital is not None and quantity is not None:
            raise serializers.ValidationError("Provide either capital or quantity, not both.")
        return attrs


class SpotTradeSerializer(BaseTradeSerializer):
    symbol = serializers.CharField(max_length=20)
    side = serializers.ChoiceField(choices=["buy", "long", "sell", "short"])
    capital = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    order_type = serializers.ChoiceField(choices=["market", "market_order", "limit", "limit_order"], default="market", required=False)
    price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)
    trigger_price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)

class MarginTradeSerializer(BaseTradeSerializer):
    symbol = serializers.CharField(max_length=20)
    side = serializers.ChoiceField(choices=["buy", "long", "sell", "short"])
    capital = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    leverage = serializers.DecimalField(max_digits=20, decimal_places=2, min_value=Decimal("1.00"))
    order_type = serializers.ChoiceField(choices=["market", "market_order", "limit", "limit_order", "stop_limit"], default="market", required=False)
    price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)
    trigger_price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)

class FuturesTradeSerializer(BaseTradeSerializer):
    symbol = serializers.CharField(max_length=20)
    side = serializers.ChoiceField(choices=["buy", "long", "sell", "short"])
    capital = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    quantity = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=MIN_TRADE_AMOUNT, required=False, allow_null=True)
    leverage = serializers.DecimalField(max_digits=20, decimal_places=2, min_value=Decimal("1.00"))
    order_type = serializers.ChoiceField(choices=["market", "market_order", "limit", "limit_order", "stop_market", "stop_limit"], default="market", required=False)
    price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)
    trigger_price = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, required=False, allow_null=True)


class ClosePositionSerializer(serializers.Serializer):
    position_id = serializers.IntegerField(min_value=1)


class CancelOrderSerializer(serializers.Serializer):
    order_id = serializers.IntegerField(min_value=1)


class SeedUserSerializer(serializers.Serializer):
    userid = serializers.CharField(max_length=64)
    balance = serializers.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, min_value=Decimal("0"))


class CRMClientSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    slug = serializers.SlugField(max_length=60)
    api_key = serializers.CharField(max_length=128)
    webhook_url = serializers.URLField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False, default=True)
