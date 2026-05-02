# engines/liquidation_engine.py

from decimal import Decimal


def should_liquidate(position, current_price: Decimal):

    if position.side == "long":
        return current_price <= position.liquidation_price
    else:
        return current_price >= position.liquidation_price