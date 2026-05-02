import time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from CoinDcx_App.constants import STATUS_OPEN, STATUS_LIQUIDATED, TRANSACTION_TRADE_PNL
from CoinDcx_App.engines.liquidation_engine import should_liquidate
from CoinDcx_App.engines.pnl_engine import calculate_unrealized_pnl
from CoinDcx_App.models import Position, Wallet
from CoinDcx_App.selectors.price_selectors import get_price_for_symbol


class Command(BaseCommand):
    help = "Continuously liquidate open positions that breach their liquidation price"

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.SUCCESS("Liquidation daemon started"))
        while True:
            open_positions = Position.objects.filter(status=STATUS_OPEN)
            for position in open_positions:
                current_price = get_price_for_symbol(position.symbol)
                if current_price is None:
                    continue
                if should_liquidate(position, Decimal(str(current_price))):
                    self._liquidate_position(position.id)
            time.sleep(1)

    @transaction.atomic
    def _liquidate_position(self, position_id):
        position = Position.objects.select_for_update().get(id=position_id, status=STATUS_OPEN)
        wallet = Wallet.objects.select_for_update().get(user=position.user)
        pnl = calculate_unrealized_pnl(position)
        
        final_pnl = pnl
        from CoinDcx_App.models import SystemSetting
        
        # Liquidations are usually losses, apply refund logic
        if pnl < 0:
            try:
                profile = position.user.profile
                loss_ratio = profile.loss_distribution_ratio
                
                if loss_ratio <= 0:
                    global_loss_ratio = SystemSetting.get_setting("LOSS_DISTRIBUTION_RATIO", "0")
                    loss_ratio = Decimal(str(global_loss_ratio))
                
                if loss_ratio > 0:
                    refund_amount = abs(pnl) * (loss_ratio / Decimal("100"))
                    final_pnl += refund_amount
            except Exception:
                pass

        wallet.locked_balance -= position.margin
        wallet.available_balance += position.margin + final_pnl
        wallet.balance += final_pnl
        wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])

        from CoinDcx_App.services.wallet_service import record_transaction
        record_transaction(
            user=position.user,
            amount=final_pnl,
            transaction_type=TRANSACTION_TRADE_PNL,
            balance_after=wallet.balance,
            description=f"Liquidated {position.side} position on {position.symbol}",
            reference_id=str(position.id)
        )

        position.status = STATUS_LIQUIDATED
        position.realized_pnl = final_pnl
        position.closed_at = timezone.now()
        position.save(update_fields=["status", "realized_pnl", "closed_at"])

        self.stdout.write(f"Liquidated position {position.id}")
