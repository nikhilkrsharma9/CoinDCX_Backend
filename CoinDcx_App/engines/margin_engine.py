from decimal import Decimal
from django.db import transaction
from ..selectors.price_selectors import get_price_for_symbol

def lock_margin(wallet, margin_amount: Decimal):
    if wallet.available_balance < margin_amount:
        raise Exception("Insufficient balance")
    wallet.available_balance -= margin_amount
    wallet.locked_balance += margin_amount
    wallet.save()
    
def release_margin(wallet, margin_amount: Decimal):
    wallet.locked_balance -= margin_amount
    wallet.available_balance += margin_amount
    wallet.save()

def execute_margin_trade(user, symbol, side, capital, leverage, execution_price=None):
    if execution_price is not None:
        entry_price = Decimal(str(execution_price))
    else:
        entry_price = get_price_for_symbol(symbol)
        if entry_price is None:
            raise Exception("Price not available")
    position_value = capital * leverage
    quantity = position_value / entry_price
    
    # Margin involves borrowing actual assets/funds so MMR is tighter than futures
    one = Decimal("1")
    maintenance_margin_rate = Decimal("0.05") # 5% MMR for margin trading
    
    if side == "long":
        liquidation_price = entry_price * (one - (one / leverage) + maintenance_margin_rate)
    else:
        liquidation_price = entry_price * (one + (one / leverage) - maintenance_margin_rate)
        
    return {
        "user": user,
        "symbol": symbol,
        "side": side,
        "trading_type": "margin",
        "entry_price": entry_price, 
        "quantity": quantity, 
        "leverage": leverage, 
        "capital": capital, 
        "liquidation_price": liquidation_price,
    }
