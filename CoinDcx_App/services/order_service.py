from decimal import Decimal
from django.db import transaction
from CoinDcx_App.models import Order, Position, Wallet
from CoinDcx_App.engines.spot_engine import execute_spot_trade
from CoinDcx_App.engines.margin_engine import execute_margin_trade, lock_margin
from CoinDcx_App.engines.futures_engine import execute_futures_trade
from CoinDcx_App.selectors.price_selectors import get_price_for_symbol
from CoinDcx_App.services.market_data import get_market_rules


from CoinDcx_App.constants import (
    SIDE_ALIASES,
    ORDER_TYPE_ALIASES,
    STATUS_OPEN,
    STATUS_UNTRIGGERED,
    ORDER_TYPE_MARKET,
    ORDER_TYPE_LIMIT,
    ORDER_TYPE_STOP_MARKET,
    ORDER_TYPE_STOP_LIMIT,
    SIDE_LONG
)


def _normalize_order_inputs(capital, quantity, leverage, order_type, price, trigger_price):
    normalized_capital = Decimal(str(capital)) if capital is not None else None
    normalized_quantity = Decimal(str(quantity)) if quantity is not None else None
    leverage = Decimal(str(leverage))
    normalized_price = Decimal(str(price)) if price is not None else None
    normalized_trigger = Decimal(str(trigger_price)) if trigger_price is not None else None
    normalized_order_type = ORDER_TYPE_ALIASES.get((order_type or "market").lower())
    if normalized_order_type is None:
        raise Exception("Unsupported order type")
    return normalized_capital, normalized_quantity, leverage, normalized_order_type, normalized_price, normalized_trigger


def normalize_side(side):
    normalized_side = SIDE_ALIASES.get((side or "").lower())
    if normalized_side is None:
        raise Exception("Unsupported side")
    return normalized_side


def _current_price(symbol):
    price = get_price_for_symbol(symbol)
    if price is None:
        raise Exception("Price not available")
    return price


def _apply_pip_spread(user, market_price, side):
    from CoinDcx_App.models import Profile, SystemSetting
    try:
        profile = Profile.objects.get(user=user)
        if profile.pip_spread and profile.pip_spread != Decimal("0.00"):
            pip_spread = profile.pip_spread
        else:
            global_pip = SystemSetting.get_setting("PIP_SPREAD", "0.00")
            pip_spread = Decimal(str(global_pip))
    except Exception:
        pip_spread = Decimal("0.00")
        
    if pip_spread == Decimal("0.00"):
        return market_price
        
    spread_factor = pip_spread / Decimal("100")
    if side == "long":
        return market_price * (Decimal("1") + spread_factor)
    elif side == "short":
        return market_price * (Decimal("1") - spread_factor)
    return market_price


def _validate_order(symbol, side, capital, leverage, trading_type, order_type, price, trigger_price, market_price):
    rules = get_market_rules(symbol)
    if not rules:
        raise Exception("Symbol not supported")

    if capital <= 0:
        raise Exception("Capital must be greater than zero")

    allowed_order_types = rules["order_types"].get(trading_type, set())
    if order_type not in allowed_order_types:
        raise Exception(f"{order_type} is not supported for {trading_type}")

    if trading_type == "spot":
        if side != "long":
            raise Exception("Spot only supports buy-side execution in this simulator")
        if leverage != Decimal("1"):
            raise Exception("Spot leverage must be 1")
    else:
        if leverage < Decimal("1"):
            raise Exception("Leverage must be at least 1")

    effective_price = price if price is not None else market_price
    if effective_price <= 0:
        raise Exception("Price must be greater than zero")

    quantity = (capital if trading_type == "spot" else capital * leverage) / effective_price
    if quantity <= 0:
        raise Exception("Order quantity must be greater than zero")

    if order_type == "limit" and (price is None or price <= 0):
        raise Exception("Limit price is required")

    if order_type == "stop_market":
        if trigger_price is None or trigger_price <= 0:
            raise Exception("Trigger price is required")

    if order_type == "stop_limit":
        if trigger_price is None or trigger_price <= 0:
            raise Exception("Trigger price is required")
        if price is None or price <= 0:
            raise Exception("Limit price is required")


def _derive_capital_and_quantity(capital, quantity, leverage, trading_type, order_type, price, market_price):
    effective_price = price if order_type in {"limit", "stop_limit"} and price is not None else market_price
    if capital is None and quantity is None:
        raise Exception("Either capital or quantity is required")
    if capital is not None and quantity is not None:
        raise Exception("Provide either capital or quantity, not both")

    leverage_multiplier = Decimal("1") if trading_type == "spot" else leverage
    if quantity is not None:
        notional = quantity * effective_price
        capital = notional / leverage_multiplier
        return capital, quantity

    notional = capital if trading_type == "spot" else capital * leverage
    quantity = notional / effective_price
    return capital, quantity


def _build_execution(user, symbol, side, capital, leverage, trading_type, execution_price=None):
    if trading_type == "spot":
        return execute_spot_trade(user, symbol, side, capital, execution_price=execution_price)
    if trading_type == "margin":
        return execute_margin_trade(user, symbol, side, capital, leverage, execution_price=execution_price)
    if trading_type == "futures":
        return execute_futures_trade(user, symbol, side, capital, leverage, execution_price=execution_price)
    raise Exception("Invalid trading type")


def _should_fill_limit_order(side, limit_price, market_price):
    if side == "long":
        return market_price <= limit_price
    return market_price >= limit_price


def _should_trigger_stop_order(side, trigger_price, market_price):
    if side == "long":
        return market_price >= trigger_price
    return market_price <= trigger_price


def _create_position_and_fill_order(order, execution, margin):
    # margin here is the full locked amount (capital + fee)
    position_margin = order.reserved_margin - order.fee
    position = Position.objects.create(
        user=order.user,
        symbol=order.symbol,
        side=order.side,
        trading_type=order.trading_type,
        entry_price=execution["entry_price"],
        market_price=order.market_price,
        quantity=execution["quantity"],
        leverage=execution["leverage"],
        margin=position_margin,
        fee=order.fee,
        liquidation_price=execution["liquidation_price"],
    )
    order.price = execution["entry_price"]
    order.quantity = execution["quantity"]
    order.leverage = execution["leverage"]
    order.status = "filled"
    order.save(update_fields=["price", "quantity", "leverage", "status"])
    return position


def _active_order_statuses():
    return ["open", "untriggered"]


@transaction.atomic
def place_order(user, symbol, side, capital=None, quantity=None, leverage=Decimal("1"), trading_type="spot", order_type="market", price=None, trigger_price=None):
    wallet = Wallet.objects.select_for_update().get(user=user)
    symbol = (symbol or "").upper()
    side = normalize_side(side)
    capital, quantity, leverage, order_type, price, trigger_price = _normalize_order_inputs(capital, quantity, leverage, order_type, price, trigger_price)

    if trading_type == "spot":
        leverage = Decimal("1")

    from CoinDcx_App.models import SystemSetting
    raw_market_price = _current_price(symbol)
    market_price = _apply_pip_spread(user, raw_market_price, side)
    capital, requested_quantity = _derive_capital_and_quantity(capital, quantity, leverage, trading_type, order_type, price, market_price)
    
    trade_fee_percent = Decimal(SystemSetting.get_setting("TRADE_FEE_PERCENT", "0.00"))
    fee_amount = (capital * (trade_fee_percent / Decimal("100"))).quantize(Decimal("0.0001"))
    margin = capital + fee_amount

    if wallet.available_balance < margin:
        raise Exception("Insufficient balance")

    _validate_order(symbol, side, capital, leverage, trading_type, order_type, price, trigger_price, market_price)

    wallet.available_balance -= margin
    wallet.locked_balance += margin
    wallet.save(update_fields=["available_balance", "locked_balance", "updated_at"])

    from .wallet_service import record_transaction
    record_transaction(
        user=user,
        amount=-margin,
        transaction_type="trade_margin_lock",
        balance_after=wallet.balance,
        description=f"Locked margin and fee for {order_type} {side} order on {symbol}",
        reference_id=None 
    )

    order = Order.objects.create(
        user=user,
        symbol=symbol,
        side=side,
        order_type=order_type,
        trading_type=trading_type,
        price=price if order_type in {"limit", "stop_limit"} else market_price,
        market_price=raw_market_price,
        trigger_price=trigger_price,
        quantity=requested_quantity,
        requested_quantity=requested_quantity,
        reserved_margin=margin,
        fee=fee_amount,
        leverage=Decimal("1") if trading_type == "spot" else leverage,
        status="untriggered" if order_type in {"stop_market", "stop_limit"} else "open",
    )

    if order_type == "market":
        execution = _build_execution(user, symbol, side, capital, leverage, trading_type, execution_price=market_price)
        position = _create_position_and_fill_order(order, execution, margin)
        return {"order": order, "position": position, "filled": True, "requested_quantity": requested_quantity, "capital": capital}

    if order_type == "limit":
        if _should_fill_limit_order(side, price, market_price):
            execution = _build_execution(user, symbol, side, capital, leverage, trading_type, execution_price=price)
            position = _create_position_and_fill_order(order, execution, margin)
            return {"order": order, "position": position, "filled": True, "requested_quantity": requested_quantity, "capital": capital}

        return {"order": order, "position": None, "filled": False, "requested_quantity": requested_quantity, "capital": capital}

    if order_type == "stop_market":
        if _should_trigger_stop_order(side, trigger_price, market_price):
            execution = _build_execution(user, symbol, side, capital, leverage, trading_type, execution_price=market_price)
            position = _create_position_and_fill_order(order, execution, margin)
            return {"order": order, "position": position, "filled": True, "requested_quantity": requested_quantity, "capital": capital}
        return {"order": order, "position": None, "filled": False, "requested_quantity": requested_quantity, "capital": capital}

    if order_type == "stop_limit":
        if _should_trigger_stop_order(side, trigger_price, market_price) and _should_fill_limit_order(side, price, market_price):
            execution = _build_execution(user, symbol, side, capital, leverage, trading_type, execution_price=price)
            position = _create_position_and_fill_order(order, execution, margin)
            return {"order": order, "position": position, "filled": True, "requested_quantity": requested_quantity, "capital": capital}
        return {"order": order, "position": None, "filled": False, "requested_quantity": requested_quantity, "capital": capital}

    raise Exception("Unsupported order type")


@transaction.atomic
def cancel_order(order_id, user):
    order = Order.objects.select_for_update().get(id=order_id, user=user, status__in=_active_order_statuses())
    wallet = Wallet.objects.select_for_update().get(user=user)
    reservation = _reserved_margin_for_order(order)
    wallet.locked_balance -= reservation
    wallet.available_balance += reservation
    wallet.save(update_fields=["available_balance", "locked_balance", "updated_at"])

    from .wallet_service import record_transaction
    record_transaction(
        user=user,
        amount=reservation,
        transaction_type="trade_margin_release",
        balance_after=wallet.balance,
        description=f"Released margin from cancelled {order.order_type} order on {order.symbol}",
        reference_id=str(order.id)
    )

    order.status = "cancelled"
    order.save(update_fields=["status"])
    return order


def _reserved_margin_for_order(order):
    return Decimal(str(order.reserved_margin or 0))


@transaction.atomic
def process_pending_orders(user=None):
    orders = Order.objects.select_for_update().filter(status__in=_active_order_statuses())
    if user is not None:
        orders = orders.filter(user=user)

    filled = []
    for order in orders:
        market_price = _current_price(order.symbol)
        market_price = _apply_pip_spread(order.user, market_price, order.side)
        if order.order_type == "limit":
            if not _should_fill_limit_order(order.side, Decimal(str(order.price)), market_price):
                continue
            execution_price = order.price
        elif order.order_type == "stop_market":
            if not order.trigger_price or not _should_trigger_stop_order(order.side, Decimal(str(order.trigger_price)), market_price):
                continue
            execution_price = market_price
        elif order.order_type == "stop_limit":
            if not order.trigger_price or not _should_trigger_stop_order(order.side, Decimal(str(order.trigger_price)), market_price):
                continue
            if order.status != "open":
                order.status = "open"
                order.save(update_fields=["status"])
            if not _should_fill_limit_order(order.side, Decimal(str(order.price)), market_price):
                continue
            execution_price = order.price
        else:
            continue

        capital = Decimal(str(order.reserved_margin or 0))
        if capital <= 0:
            continue
        execution = _build_execution(
            order.user,
            order.symbol,
            order.side,
            capital,
            order.leverage,
            order.trading_type,
            execution_price=execution_price,
        )
        position = _create_position_and_fill_order(order, execution, capital)
        filled.append((order, position))
    return filled

@transaction.atomic
def open_position(user, symbol, side, capital, leverage, trading_type="spot"):
    result = place_order(
        user=user,
        symbol=symbol,
        side=side,
        capital=capital,
        leverage=leverage,
        trading_type=trading_type,
        order_type="market",
    )
    return result["position"]
