from django.db import models

class FundingRecord(models.Model):
    symbol = models.CharField(max_length=20)
    funding_rate = models.DecimalField(max_digits=20, decimal_places=8)
    applied_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"{self.symbol} - Funding"