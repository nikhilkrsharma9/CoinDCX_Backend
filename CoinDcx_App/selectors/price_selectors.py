import json
from decimal import Decimal

from CoinDcx_App.engines.redis_engine import get_redis_client
from CoinDcx_App.services.market_data import get_static_prices


def get_all_prices():
    prices = get_static_prices()
    try:
        r = get_redis_client()
        keys = r.keys("ref_price:*")
        if keys:
            values = r.mget(keys)
            for key, value in zip(keys, values):
                symbol = key.replace("ref_price:", "")
                try:
                    if not value:
                        continue

                    if isinstance(value, str) and value.startswith("{"):
                        parsed = json.loads(value)
                        if "price" in parsed and parsed["price"] is not None:
                            parsed["price"] = float(parsed["price"])
                        for k in (
                            "trade_size",
                            "trade_price",
                            "bid_size",
                            "bid_price",
                            "mid_price",
                            "ask_size",
                            "ask_price",
                        ):
                            if k in parsed and parsed[k] is not None:
                                parsed[k] = float(parsed[k])
                        prices[symbol] = parsed
                        canonical_symbol = symbol.upper()
                        if canonical_symbol in prices:
                            prices[canonical_symbol] = {**parsed, "symbol": canonical_symbol}
                    else:
                        prices[symbol] = {
                            "type": "legacy",
                            "symbol": symbol,
                            "price": float(value),
                        }
                        canonical_symbol = symbol.upper()
                        if canonical_symbol in prices:
                            prices[canonical_symbol] = {
                                "type": "legacy",
                                "symbol": canonical_symbol,
                                "price": float(value),
                            }
                except (ValueError, TypeError, json.JSONDecodeError):
                    continue
    except Exception:
        pass

    return prices


def get_price_for_symbol(symbol):
    normalized = (symbol or "").upper()
    prices = get_all_prices()
    payload = prices.get(normalized.lower()) or prices.get(normalized)
    if not payload:
        return None

    if isinstance(payload, dict):
        price = payload.get("price")
    else:
        price = payload

    if price is None:
        return None

    return Decimal(str(price))
