from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()


from CoinDcx_App.constants import (
    DEFAULT_MAX_DIGITS,
    DEFAULT_DECIMAL_PLACES,
    CRYPTO_MAX_DIGITS,
    CRYPTO_DECIMAL_PLACES,
    DEPOSIT_STATUS_CHOICES,
    DEPOSIT_STATUS_WAITING,
    WITHDRAWAL_STATUS_CHOICES,
    WITHDRAWAL_STATUS_PENDING
)

class CryptoDeposit(models.Model):
    user                = models.ForeignKey(User, on_delete=models.CASCADE, related_name="crypto_deposits")
    # NOWPayments fields
    nowpay_payment_id   = models.CharField(max_length=64, unique=True)
    pay_currency        = models.CharField(max_length=20)          # e.g. btc, eth, usdttrc20
    pay_amount          = models.DecimalField(max_digits=CRYPTO_MAX_DIGITS, decimal_places=CRYPTO_DECIMAL_PLACES, null=True, blank=True)
    pay_address         = models.CharField(max_length=256)         # deposit address shown to user
    network             = models.CharField(max_length=40, blank=True)  # e.g. trc20, erc20, bep20
    # What user asked to receive (always USDT equivalent credited)
    price_currency      = models.CharField(max_length=10, default="usd")
    price_amount        = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    # Actual received
    actually_paid       = models.DecimalField(max_digits=CRYPTO_MAX_DIGITS, decimal_places=CRYPTO_DECIMAL_PLACES, default=0)
    outcome_amount      = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    # Lifecycle
    status              = models.CharField(max_length=20, choices=DEPOSIT_STATUS_CHOICES, default=DEPOSIT_STATUS_WAITING)
    txhash              = models.CharField(max_length=128, blank=True, null=True)
    wallet_credited     = models.BooleanField(default=False)
    credited_at         = models.DateTimeField(blank=True, null=True)
    created_at          = models.DateTimeField(auto_now_add=True)
    updated_at          = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} | {self.pay_currency.upper()} | {self.status}"


class CryptoWithdrawal(models.Model):
    user            = models.ForeignKey(User, on_delete=models.CASCADE, related_name="crypto_withdrawals")
    currency        = models.CharField(max_length=20)         # e.g. btc, eth, usdttrc20
    network         = models.CharField(max_length=40, blank=True)
    to_address      = models.CharField(max_length=256)
    amount_usd      = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES)
    amount_crypto   = models.DecimalField(max_digits=CRYPTO_MAX_DIGITS, decimal_places=CRYPTO_DECIMAL_PLACES, null=True, blank=True)
    fee_usd         = models.DecimalField(max_digits=10, decimal_places=4, default=0)
    total_deducted_usd = models.DecimalField(max_digits=DEFAULT_MAX_DIGITS, decimal_places=DEFAULT_DECIMAL_PLACES, default=0)
    status          = models.CharField(max_length=12, choices=WITHDRAWAL_STATUS_CHOICES, default=WITHDRAWAL_STATUS_PENDING)
    txhash          = models.CharField(max_length=128, blank=True, null=True)
    wallet_released = models.BooleanField(default=False)
    nowpay_payout_id = models.CharField(max_length=64, blank=True, null=True)
    nowpay_payout_status = models.CharField(max_length=32, blank=True, null=True)
    nowpay_payout_error = models.TextField(blank=True, null=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} | -{self.amount_usd} USD | {self.currency.upper()} | {self.status}"
