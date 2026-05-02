from decimal import Decimal
from ..selectors.price_selectors import get_price_for_symbol

def execute_spot_trade(user, symbol, side, capital, execution_price=None):
    if side == "short":
        raise Exception("Short selling is not allowed in pure spot trading.")

    if execution_price is not None:
        entry_price = Decimal(str(execution_price))
    else:
        entry_price = get_price_for_symbol(symbol)
        if entry_price is None:
            raise Exception("Price not available")
    quantity = capital / entry_price
    
    return {
        "user": user,
        "symbol": symbol,
        "side": side,
        "trading_type": "spot",
        "entry_price": entry_price, 
        "quantity": quantity, 
        "leverage": Decimal("1"), 
        "capital": capital, 
        "liquidation_price": Decimal("0"),
    }
