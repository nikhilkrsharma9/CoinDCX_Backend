from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

from CoinDcx_App.constants import (
    DEFAULT_MAX_DIGITS,
    DEFAULT_DECIMAL_PLACES,
    SIDE_CHOICES,
    POSITION_STATUS_CHOICES,
    TRADING_TYPE_CHOICES,
    TRADING_TYPE_SPOT,
    STATUS_OPEN
)

class Position(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    symbol = models.CharField(max_length=20)
    side = models.CharField(max_length=10, choices=SIDE_CHOICES)
    trading_type = models.CharField(max_length=15, choices=TRADING_TYPE_CHOICES, default=TRADING_TYPE_SPOT)
    entry_price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    market_price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, null=True, blank=True)
    quantity = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    leverage = models.DecimalField(max_digits=10, decimal_places=2)
    margin  = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    fee = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    liquidation_price = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    status = models.CharField(max_length=15, choices=POSITION_STATUS_CHOICES, default=STATUS_OPEN)
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    realized_pnl = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)

    def __str__(self):
        return f"{self.user.username}{self.symbol}{self.side}"
    class Meta:
        indexes = [
            models.Index(fields=["user","status"]),
            models.Index(fields=["symbol"]),
        ]
