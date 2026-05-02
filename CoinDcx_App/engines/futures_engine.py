from decimal import Decimal
from ..selectors.price_selectors import get_price_for_symbol

def execute_futures_trade(user, symbol, side, capital, leverage, execution_price=None):
    if execution_price is not None:
        entry_price = Decimal(str(execution_price))
    else:
        entry_price = get_price_for_symbol(symbol)
        if entry_price is None:
            raise Exception("Price not available")
    position_value = capital * leverage
    quantity = position_value / entry_price
    
    # Futures typically allow higher leverage by having a lower maintenance margin
    one = Decimal("1")
    maintenance_margin_rate = Decimal("0.005") # 0.5% MMR for futures
    
    if side == "long":
        liquidation_price = entry_price * (one - (one / leverage) + maintenance_margin_rate)
    else:
        liquidation_price = entry_price * (one + (one / leverage) - maintenance_margin_rate)
        
    return {
        "user": user,
        "symbol": symbol,
        "side": side,
        "trading_type": "futures",
        "entry_price": entry_price, 
        "quantity": quantity, 
        "leverage": leverage, 
        "capital": capital, 
        "liquidation_price": liquidation_price,
    }
