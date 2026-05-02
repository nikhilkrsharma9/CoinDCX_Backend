from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

from CoinDcx_App.constants import (
    DEFAULT_MAX_DIGITS,
    DEFAULT_DECIMAL_PLACES,
    ORDER_TYPE_CHOICES,
    ORDER_STATUS_CHOICES,
    TRADING_TYPE_CHOICES,
    TRADING_TYPE_SPOT,
    STATUS_OPEN
)

class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    symbol = models.CharField(max_length=20)
    side = models.CharField(max_length=10)
    order_type = models.CharField(max_length=12, choices=ORDER_TYPE_CHOICES)
    trading_type = models.CharField(max_length=15, choices=TRADING_TYPE_CHOICES, default=TRADING_TYPE_SPOT)
    price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, null=True, blank=True)
    market_price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, null=True, blank=True, help_text="Original price before pip spread")
    trigger_price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, null=True, blank=True)
    quantity = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    requested_quantity = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    reserved_margin = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    fee = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    leverage = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=15, choices=ORDER_STATUS_CHOICES, default=STATUS_OPEN)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"Order {self.id} - {self.symbol}"

    class Meta:
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["symbol"]),
            models.Index(fields=["created_at"]),
        ]
