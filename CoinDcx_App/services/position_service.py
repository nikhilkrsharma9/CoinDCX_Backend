from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from CoinDcx_App.constants import (
    STATUS_OPEN,
    STATUS_CLOSED,
    TRANSACTION_TRADE_PNL
)
from ..engines.pnl_engine import calculate_unrealized_pnl
from ..engines.margin_engine import release_margin
from ..models import Position, Wallet


@transaction.atomic
def close_position(position_id, user):
    position = Position.objects.select_for_update().get(id=position_id, user=user, status=STATUS_OPEN)
    wallet = Wallet.objects.select_for_update().get(user=user)
    pnl = calculate_unrealized_pnl(position)

    final_pnl = pnl
    from ..models import SystemSetting

    
    # Apply bonus only if profit is positive
    if pnl > 0:
        try:
            profile = user.profile
            bonus_percentage = profile.trade_profit_bonus_percentage
            
            # If user-specific bonus is 0, check for global default
            if bonus_percentage <= 0:
                global_bonus = SystemSetting.get_setting("TRADE_PROFIT_BONUS", "0")
                bonus_percentage = Decimal(str(global_bonus))

            if bonus_percentage > 0:
                bonus_amount = pnl * (bonus_percentage / Decimal("100"))
                final_pnl += bonus_amount
        except Exception:
            # Fallback if profile doesn't exist or other error
            pass
    elif pnl < 0:
        try:
            profile = user.profile
            loss_ratio = profile.loss_distribution_ratio
            
            # If user-specific ratio is 0, check for global default
            if loss_ratio <= 0:
                global_loss_ratio = SystemSetting.get_setting("LOSS_DISTRIBUTION_RATIO", "0")
                loss_ratio = Decimal(str(global_loss_ratio))
            
            if loss_ratio > 0:
                refund_amount = abs(pnl) * (loss_ratio / Decimal("100"))
                final_pnl += refund_amount
        except Exception:
            # Fallback
            pass

    from .wallet_service import record_transaction
    
    wallet.locked_balance -= position.margin
    wallet.available_balance += position.margin + final_pnl
    wallet.balance += final_pnl
    wallet.save()
    
    # Log the PnL event
    record_transaction(
        user=user,
        amount=final_pnl,
        transaction_type="trade_pnl",
        balance_after=wallet.balance,
        description=f"Closed {position.side} position on {position.symbol}",
        reference_id=str(position.id)
    )
    
    # If there was a bonus or refund included in final_pnl, we could log them separately,
    # but for now, logging the final net impact is the most critical for audit.

    position.realized_pnl = final_pnl
    position.status = STATUS_CLOSED
    position.closed_at = timezone.now()
    position.save()
    return position
