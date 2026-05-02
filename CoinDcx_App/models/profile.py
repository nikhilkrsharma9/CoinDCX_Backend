import uuid
from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    referral_code = models.CharField(max_length=20, unique=True, blank=True)
    referred_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name="referrals")
    trade_profit_bonus_percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, help_text="Percentage bonus on positive trade profit.")
    loss_distribution_ratio = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, help_text="Percentage of loss to be returned to user.")
    pip_spread = models.DecimalField(max_digits=5, decimal_places=2, default=0.00, help_text="Pip spread percentage applied to entry prices.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.referral_code:
            self.referral_code = str(uuid.uuid4())[:8].upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Profile of {self.user.username}"
