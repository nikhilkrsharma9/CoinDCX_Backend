from __future__ import annotations

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from CoinDcx_App.models import CRMClient, CryptoDeposit, CryptoWithdrawal, Order, Position, Wallet
from CoinDcx_App.constants import (
    STATUS_OPEN,
    WITHDRAWAL_STATUS_PENDING,
    DEPOSIT_STATUS_FINISHED,
    TRANSACTION_ADMIN_ADJUST
)
from CoinDcx_App.api.permissions import HasAdminAPIKey
from CoinDcx_App.engines.pnl_engine import calculate_unrealized_pnl
from CoinDcx_App.selectors.price_selectors import get_all_prices, get_price_for_symbol
from CoinDcx_App.services.order_service import process_pending_orders
from CoinDcx_App.services.crm_auth import resolve_crm_client, get_or_create_tenant_user
from CoinDcx_App.services.market_data import STATIC_MARKETS, get_market_ticker


User = get_user_model()


from CoinDcx_App.serializers import CRMClientSerializer, SeedUserSerializer


def _crm_payload(crm_client):
    return {
        "id": crm_client.id,
        "name": crm_client.name,
        "slug": crm_client.slug,
        "api_key": crm_client.api_key,
        "is_active": crm_client.is_active,
        "webhook_url": crm_client.webhook_url,
    }


def _wallet_payload(wallet: Wallet):
    return {
        "balance": str(wallet.balance),
        "available_balance": str(wallet.available_balance),
        "locked_balance": str(wallet.locked_balance),
    }


def _public_side(side: str):
    return "buy" if side == "long" else "sell"


def _public_order_type(order_type: str):
    aliases = {
        "market": "market_order",
        "limit": "limit_order",
        "stop_market": "stop_market",
        "stop_limit": "stop_limit",
    }
    return aliases.get(order_type, order_type)


class SessionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        return Response(
            {
                "status": "ok",
                "crm": _crm_payload(getattr(request, "crm_client", resolve_crm_client())),
                "user": {
                    "id": request.user.id,
                    "username": request.user.username,
                    "userid": getattr(request, "crm_user_id", request.user.username),
                },
                "wallet": _wallet_payload(wallet),
            }
        )


class MarketListAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        live_prices = get_all_prices()
        markets = []
        seen = set()
        quote_suffixes = ["USDT", "USDC", "USD", "INR", "TRY", "EUR", "GBP", "BTC", "ETH", "SOL"]

        for raw_symbol, payload in sorted(live_prices.items()):
            if not payload or not isinstance(payload, dict) or payload.get("price") is None:
                continue

            symbol = str(raw_symbol).upper()
            if symbol in seen:
                continue
            seen.add(symbol)

            target_currency = next((suffix for suffix in quote_suffixes if symbol.endswith(suffix)), "")
            base_currency = symbol[: -len(target_currency)] if target_currency else symbol
            static_data = STATIC_MARKETS.get(symbol)

            markets.append(
                {
                    "symbol": symbol,
                    "base_currency_short_name": base_currency or symbol,
                    "target_currency_short_name": target_currency or "USD",
                    "last_price": str(payload["price"]),
                    "change_24h": str(static_data["change_24h"]) if static_data else "0",
                    "volume_24h": str(static_data["volume_24h"]) if static_data else "0",
                }
            )
        return Response({"status": "ok", "markets": markets})


class MarketTickerAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request, symbol):
        ticker = get_market_ticker(symbol)
        if not ticker:
            return Response({"status": "error", "message": "Symbol not found"}, status=404)
        live_price = get_price_for_symbol(symbol)
        if live_price is not None:
            ticker["last_price"] = str(live_price)
        return Response({"status": "ok", "ticker": ticker})


class PortfolioSummaryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        positions = Position.objects.filter(user=request.user, status=STATUS_OPEN).order_by("-opened_at")
        open_margin = sum((position.margin for position in positions), Decimal("0"))
        unrealized = sum((calculate_unrealized_pnl(position) for position in positions), Decimal("0"))
        return Response(
            {
                "status": "ok",
                "wallet": _wallet_payload(wallet),
                "portfolio": {
                    "crm": getattr(request, "crm_client", None).slug if getattr(request, "crm_client", None) else "public",
                    "open_positions": positions.count(),
                    "margin_in_use": str(open_margin),
                    "unrealized_pnl": str(unrealized),
                },
            }
        )


class OrderHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        process_pending_orders(user=request.user)
        orders = Order.objects.filter(user=request.user).order_by("-created_at")[:100]
        data = [
            {
                "id": order.id,
                "symbol": order.symbol,
                "side": _public_side(order.side),
                "order_type": _public_order_type(order.order_type),
                "trading_type": order.trading_type,
                "price": str(order.price or ""),
                "trigger_price": str(order.trigger_price or ""),
                "quantity": str(order.quantity),
                "requested_quantity": str(order.requested_quantity),
                "reserved_margin": str(order.reserved_margin),
                "leverage": str(order.leverage),
                "status": order.status,
                "created_at": order.created_at.isoformat(),
            }
            for order in orders
        ]
        return Response({"status": "ok", "orders": data})


class TradeHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        process_pending_orders(user=request.user)
        positions = Position.objects.filter(user=request.user).order_by("-opened_at")[:100]
        data = [
            {
                "id": position.id,
                "symbol": position.symbol,
                "side": _public_side(position.side),
                "trading_type": position.trading_type,
                "entry_price": str(position.entry_price),
                "quantity": str(position.quantity),
                "status": position.status,
                "realized_pnl": str(position.realized_pnl),
                "opened_at": position.opened_at.isoformat(),
                "closed_at": position.closed_at.isoformat() if position.closed_at else None,
            }
            for position in positions
        ]
        return Response({"status": "ok", "trades": data})


class AdminSummaryAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        return Response(
            {
                "status": "ok",
                "users": User.objects.count(),
                "crm_clients": CRMClient.objects.count(),
                "wallets": Wallet.objects.count(),
                "open_positions": Position.objects.filter(status=STATUS_OPEN).count(),
                "orders": Order.objects.count(),
                "pending_deposits": CryptoDeposit.objects.exclude(status=DEPOSIT_STATUS_FINISHED).count(),
                "pending_withdrawals": CryptoWithdrawal.objects.filter(status=WITHDRAWAL_STATUS_PENDING).count(),
            }
        )



class AdminUsersAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        users = User.objects.filter(username__startswith="crm_").order_by("id")[:200]
        users = User.objects.order_by("id")[:200]
        data = []
        for user in users:
            wallet, _ = Wallet.objects.get_or_create(user=user)
            crm_slug, _, tenant_user_id = user.username.partition("__")
            data.append(
                {
                    "id": user.id,
                    "crm_slug": crm_slug if tenant_user_id else "public",
                    "userid": tenant_user_id or user.username,
                    "username": user.username,
                    "wallet": _wallet_payload(wallet),
                }
            )
        return Response({"status": "ok", "users": data})


class AdminSeedUserAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    @transaction.atomic
    def post(self, request):
        serializer = SeedUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        user_id = data["userid"].strip()
        crm_client = resolve_crm_client(
            crm_slug=request.data.get("crm_slug") or request.headers.get("X-CRM-Slug"),
            crm_api_key=request.data.get("crm_api_key") or request.headers.get("X-CRM-Key"),
        )
        user, _ = get_or_create_tenant_user(user_id, crm_client)

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=user)
        target_balance = data["balance"]
        wallet.balance = target_balance
        wallet.available_balance = target_balance
        wallet.locked_balance = Decimal("0")
        wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])

        from CoinDcx_App.services.wallet_service import record_transaction
        record_transaction(
            user=user,
            amount=target_balance,
            transaction_type="admin_adjustment",
            balance_after=target_balance,
            description=f"Admin seeded balance to {target_balance}"
        )

        return Response(
            {
                "status": "ok",
                "user": {
                    "id": user.id,
                    "crm_slug": crm_client.slug,
                    "userid": user_id,
                    "username": user.username,
                },
                "wallet": _wallet_payload(wallet),
            }
        )


class AdminDepositsAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        deposits = CryptoDeposit.objects.select_related("user").order_by("-created_at")[:200]
        data = [
            {
                "id": deposit.id,
                "crm_slug": deposit.user.username.partition("__")[0],
                "userid": deposit.user.username.partition("__")[2] or deposit.user.username,
                "payment_id": deposit.nowpay_payment_id,
                "currency": deposit.pay_currency.upper(),
                "amount_usd": str(deposit.price_amount),
                "status": deposit.status,
                "wallet_credited": deposit.wallet_credited,
                "created_at": deposit.created_at.isoformat(),
            }
            for deposit in deposits
        ]
        return Response({"status": "ok", "deposits": data})


class AdminWithdrawalsAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        withdrawals = CryptoWithdrawal.objects.select_related("user").order_by("-created_at")[:200]
        data = [
            {
                "id": withdrawal.id,
                "crm_slug": withdrawal.user.username.partition("__")[0],
                "userid": withdrawal.user.username.partition("__")[2] or withdrawal.user.username,
                "currency": withdrawal.currency.upper(),
                "amount_usd": str(withdrawal.amount_usd),
                "fee_usd": str(withdrawal.fee_usd),
                "status": withdrawal.status,
                "txhash": withdrawal.txhash,
                "created_at": withdrawal.created_at.isoformat(),
            }
            for withdrawal in withdrawals
        ]
        return Response({"status": "ok", "withdrawals": data})


class AdminPositionsAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        positions = Position.objects.select_related("user").order_by("-opened_at")[:200]
        data = [
            {
                "id": position.id,
                "crm_slug": position.user.username.partition("__")[0],
                "userid": position.user.username.partition("__")[2] or position.user.username,
                "symbol": position.symbol,
                "side": position.side,
                "trading_type": position.trading_type,
                "status": position.status,
                "margin": str(position.margin),
                "entry_price": str(position.entry_price),
                "opened_at": position.opened_at.isoformat(),
            }
            for position in positions
        ]
        return Response({"status": "ok", "positions": data})


class AdminCRMClientsAPIView(APIView):
    authentication_classes = []
    permission_classes = [HasAdminAPIKey]

    def get(self, request):
        clients = CRMClient.objects.order_by("name")
        return Response({"status": "ok", "crm_clients": [_crm_payload(client) for client in clients]})

    def post(self, request):
        serializer = CRMClientSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        client, created = CRMClient.objects.update_or_create(
            slug=serializer.validated_data["slug"],
            defaults=serializer.validated_data,
        )
        return Response(
            {"status": "ok", "created": created, "crm_client": _crm_payload(client)},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
