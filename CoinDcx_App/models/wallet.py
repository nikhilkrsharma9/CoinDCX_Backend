from django.db import models
from django.contrib.auth import get_user_model
from CoinDcx_App.constants import DEFAULT_MAX_DIGITS, DEFAULT_DECIMAL_PLACES

User = get_user_model()

class Wallet(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    balance = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    available_balance = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    locked_balance = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    def __str__(self):
        return f"{self.user.username} wallet"

class AssetBalance(models.Model):
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name="assets")
    asset = models.CharField(max_length=10) # BTC, ETH, etc.
    balance = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    locked_balance = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    
    class Meta:
        unique_together = ("wallet", "asset")
    
    def __str__(self):
        return f"{self.wallet.user.username} - {self.asset}: {self.balance}"
