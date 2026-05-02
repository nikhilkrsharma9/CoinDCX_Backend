from decimal import Decimal
from ..models import Transaction
from CoinDcx_App.constants import (
    TRANSACTION_DEPOSIT,
    TRANSACTION_WITHDRAWAL,
    TRANSACTION_TRADE_PNL,
    TRANSACTION_MARGIN_LOCK,
    TRANSACTION_MARGIN_RELEASE,
    TRANSACTION_BONUS,
    TRANSACTION_REFUND,
    TRANSACTION_ADMIN_ADJUST
)


def reconcile_wallet_balance(wallet, save: bool = False):
    expected_balance = Decimal(str(wallet.available_balance or 0)) + Decimal(str(wallet.locked_balance or 0))
    if wallet.balance != expected_balance:
        wallet.balance = expected_balance
        if save:
            wallet.save(update_fields=["balance", "updated_at"])
    return wallet


def record_transaction(user, amount, transaction_type, balance_after, description="", reference_id=None):
    """Logs a balance-changing event for audit purposes."""
    return Transaction.objects.create(
        user=user,
        amount=amount,
        transaction_type=transaction_type,
        balance_after=balance_after,
        description=description,
        reference_id=reference_id
    )


def modify_balance(wallet, amount, transaction_type, description="", reference_id=None):
    """
    Safely modifies a user's available balance and logs the transaction.
    Should be called within a transaction.atomic block.
    """
    wallet.available_balance += amount
    wallet.balance += amount
    wallet.save(update_fields=["balance", "available_balance", "updated_at"])
    
    record_transaction(
        user=wallet.user,
        amount=amount,
        transaction_type=transaction_type,
        balance_after=wallet.balance,
        description=description,
        reference_id=reference_id
    )
    return wallet
