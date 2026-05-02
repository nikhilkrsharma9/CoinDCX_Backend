# engines/pnl_engine.py

from decimal import Decimal
from CoinDcx_App.selectors.price_selectors import get_price_for_symbol


def calculate_unrealized_pnl(position):
    current_price = get_price_for_symbol(position.symbol)
    if current_price is None:
        return Decimal("0")

    from CoinDcx_App.models import Profile, SystemSetting
    try:
        profile = Profile.objects.get(user=position.user)
        if profile.pip_spread and profile.pip_spread != Decimal("0.00"):
            pip_spread = profile.pip_spread
        else:
            global_pip = SystemSetting.get_setting("PIP_SPREAD", "0.00")
            pip_spread = Decimal(str(global_pip))
    except Exception:
        pip_spread = Decimal("0.00")
        
    if pip_spread != Decimal("0.00"):
        spread_factor = pip_spread / Decimal("100")
        if position.side == "long":
            current_price = current_price * (Decimal("1") - spread_factor)
        else:
            current_price = current_price * (Decimal("1") + spread_factor)

    if position.side == "long":
        pnl = (current_price - position.entry_price) * position.quantity
    else:
        pnl = (position.entry_price - current_price) * position.quantity

    return pnl

