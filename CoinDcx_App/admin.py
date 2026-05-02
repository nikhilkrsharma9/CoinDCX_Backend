from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from CoinDcx_App.models import (
    AssetBalance,
    CRMClient,
    CryptoDeposit,
    CryptoWithdrawal,
    FundingRecord,
    Order,
    Position,
    Wallet,
    Profile,
    SystemSetting,
    Transaction,
)

User = get_user_model()
try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("sequence", "username", "email", "first_name", "last_name", "is_staff", "is_active", "date_joined")
    ordering = ("date_joined", "id")

    def get_queryset(self, request):
        return super().get_queryset(request).order_by("date_joined", "id")

    @admin.display(description="Seq")
    def sequence(self, obj):
        return obj.pk


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "referral_code", "trade_profit_bonus_percentage", "loss_distribution_ratio", "referred_by", "created_at")
    list_editable = ("trade_profit_bonus_percentage", "loss_distribution_ratio")
    search_fields = ("user__username", "referral_code")


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("id", "key", "value", "updated_at")
    search_fields = ("key",)


@admin.register(CRMClient)
class CRMClientAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "slug", "api_key", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug", "api_key")


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "balance", "available_balance", "locked_balance", "updated_at")
    search_fields = ("user__username",)


@admin.register(AssetBalance)
class AssetBalanceAdmin(admin.ModelAdmin):
    list_display = ("id", "wallet", "asset", "balance", "locked_balance")
    search_fields = ("wallet__user__username", "asset")


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "symbol", "side", "trading_type", "status", "margin", "opened_at")
    list_filter = ("status", "trading_type", "side")
    search_fields = ("user__username", "symbol")


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "symbol", "side", "order_type", "trading_type", "status", "created_at")
    list_filter = ("status", "order_type", "trading_type")
    search_fields = ("user__username", "symbol")


@admin.register(CryptoDeposit)
class CryptoDepositAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "nowpay_payment_id", "pay_currency", "price_amount", "status", "wallet_credited")
    list_filter = ("status", "wallet_credited", "pay_currency")
    search_fields = ("user__username", "nowpay_payment_id", "pay_address")


@admin.register(CryptoWithdrawal)
class CryptoWithdrawalAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "currency", "amount_usd", "fee_usd", "status", "wallet_released")
    list_filter = ("status", "wallet_released", "currency")
    search_fields = ("user__username", "to_address", "txhash")


@admin.register(FundingRecord)
class FundingRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "symbol", "funding_rate", "applied_at")
    search_fields = ("symbol",)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "transaction_type", "amount", "balance_after", "reference_id", "created_at")
    list_filter = ("transaction_type", "created_at")
    search_fields = ("user__username", "description", "reference_id")
    ordering = ("-created_at", "-id")
