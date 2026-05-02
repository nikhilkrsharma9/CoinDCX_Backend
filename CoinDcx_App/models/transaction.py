from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

from CoinDcx_App.constants import (
    DEFAULT_MAX_DIGITS,
    DEFAULT_DECIMAL_PLACES,
    TRANSACTION_TYPE_CHOICES
)

class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="transactions")
    amount = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    transaction_type = models.CharField(max_length=20, choices=TRANSACTION_TYPE_CHOICES)
    balance_after = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    description = models.TextField(blank=True)
    reference_id = models.CharField(max_length=100, blank=True, null=True, help_text="ID of the related object (Position, Deposit, etc.)")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.transaction_type}: {self.amount}"

    class Meta:
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["transaction_type"]),
            models.Index(fields=["reference_id"]),
        ]
