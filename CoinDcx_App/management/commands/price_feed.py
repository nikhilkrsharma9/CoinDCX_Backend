import json
import os

from django.core.management.base import BaseCommand
from dotenv import dotenv_values, find_dotenv, load_dotenv
from websocket import WebSocketApp

from CoinDcx_App.engines.redis_engine import get_redis_client

TIINGO_URL = "wss://api.tiingo.com/crypto"


class Command(BaseCommand):
    help = "Stream Tiingo crypto prices into Redis as ref_price:* keys"

    @staticmethod
    def _parse_quote_suffixes(raw_value):
        if not raw_value:
            return None
        parsed = tuple(part.strip().upper() for part in raw_value.split(",") if part.strip())
        return parsed or None

    @staticmethod
    def _is_supported_symbol(symbol, quote_suffixes):
        if not symbol:
            return False
        if not quote_suffixes:
            return True
        return any(symbol.endswith(suffix) for suffix in quote_suffixes)

    def handle(self, *args, **kwargs):
        dotenv_path = find_dotenv(usecwd=True)
        self.stdout.write(f".env path: {dotenv_path or 'NOT_FOUND'}")
        file_token = dotenv_values(dotenv_path).get("TIINGO_TOKEN") if dotenv_path else None
        self.stdout.write(f"TIINGO_TOKEN in .env file: {file_token!r}")

        load_dotenv(dotenv_path=dotenv_path or None, override=False)
        tiingo_token = os.getenv("TIINGO_TOKEN")
        self.stdout.write(f"TIINGO_TOKEN effective env: {tiingo_token!r}")

        if not tiingo_token:
            self.stdout.write(self.style.ERROR("TIINGO_TOKEN is not configured in .env"))
            return

        if file_token is None and tiingo_token:
            self.stdout.write(self.style.WARNING("Token is coming from process/system environment, not current .env file."))

        quote_suffixes = self._parse_quote_suffixes(os.getenv("TIINGO_QUOTE_SUFFIXES"))
        self.stdout.write(
            f"Allowed quote suffixes: {', '.join(quote_suffixes)}" if quote_suffixes else "Allowed quote suffixes: ALL"
        )

        redis_client = get_redis_client()
        self.stdout.write(self.style.SUCCESS("Starting Tiingo price feed..."))

        def on_message(ws, message):
            try:
                payload = json.loads(message)
                if payload.get("messageType") != "A":
                    return

                data = payload.get("data", [])
                if not data or len(data) < 2:
                    return

                message_type = data[0]
                symbol = (data[1] or "").upper()
                timestamp = data[2] if len(data) > 2 else None
                exchange = data[3] if len(data) > 3 else None

                if not self._is_supported_symbol(symbol, quote_suffixes):
                    return

                if message_type == "T":
                    if len(data) < 6:
                        return
                    price = data[5] if len(data) > 5 else None
                    trade_size = data[4] if len(data) > 4 else None
                    redis_payload = {
                        "type": "trade",
                        "symbol": symbol,
                        "timestamp": timestamp,
                        "exchange": exchange,
                        "price": price,
                        "trade_size": trade_size,
                        "trade_price": price,
                    }
                elif message_type == "Q":
                    if len(data) < 9:
                        return
                    bid_size = data[4] if len(data) > 4 else None
                    bid_price = data[5] if len(data) > 5 else None
                    mid_price = data[6] if len(data) > 6 else bid_price
                    ask_size = data[7] if len(data) > 7 else None
                    ask_price = data[8] if len(data) > 8 else None
                    redis_payload = {
                        "type": "quote",
                        "symbol": symbol,
                        "timestamp": timestamp,
                        "exchange": exchange,
                        "price": mid_price,
                        "bid_size": bid_size,
                        "bid_price": bid_price,
                        "mid_price": mid_price,
                        "ask_size": ask_size,
                        "ask_price": ask_price,
                    }
                else:
                    return

                if symbol and redis_payload.get("price") is not None:
                    redis_client.set(f"ref_price:{symbol}", json.dumps(redis_payload))
            except Exception as exc:
                self.stdout.write(self.style.WARNING(f"Feed parse error: {exc}"))

        def on_open(ws):
            self.stdout.write(self.style.SUCCESS("Connected to Tiingo WebSocket"))
            ws.send(
                json.dumps(
                    {
                        "eventName": "subscribe",
                        "authorization": tiingo_token,
                        "eventData": {"thresholdLevel": 2},
                    }
                )
            )

        def on_error(ws, error):
            self.stdout.write(self.style.ERROR(f"Tiingo WebSocket error: {error}"))

        def on_close(ws, close_status_code, close_msg):
            self.stdout.write(self.style.WARNING("Tiingo WebSocket closed"))

        ws = WebSocketApp(
            TIINGO_URL,
            on_message=on_message,
            on_open=on_open,
            on_error=on_error,
            on_close=on_close,
        )
        ws.run_forever()
