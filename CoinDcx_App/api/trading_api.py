from decimal import Decimal

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from CoinDcx_App.models import Order, Position, Wallet
from CoinDcx_App.constants import TRANSACTION_DEPOSIT
from CoinDcx_App.services.order_service import cancel_order, place_order, process_pending_orders
from CoinDcx_App.services.position_service import close_position
from CoinDcx_App.services.wallet_service import reconcile_wallet_balance


from CoinDcx_App.serializers import (
    AddBalanceSerializer,
    SpotTradeSerializer,
    MarginTradeSerializer,
    FuturesTradeSerializer,
    ClosePositionSerializer,
    CancelOrderSerializer,
)


def _wallet_payload(wallet):
    return {
        "balance": str(wallet.balance),
        "available_balance": str(wallet.available_balance),
        "locked_balance": str(wallet.locked_balance),
    }


def _format_decimal(value, places="0.00000001"):
    if value is None:
        return None
    return str(Decimal(str(value)).quantize(Decimal(places)))


from CoinDcx_App.constants import (
    STATUS_OPEN,
    STATUS_UNTRIGGERED,
    ORDER_TYPE_MARKET,
    TRANSACTION_DEPOSIT
)

def _public_side(side):
    return "buy" if side == "long" else "sell"


def _public_order_type(order_type):
    aliases = {
        "market": "market_order",
        "limit": "limit_order",
        "stop_market": "stop_market",
        "stop_limit": "stop_limit",
    }
    return aliases.get(order_type, order_type)


class WalletCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        wallet, created = Wallet.objects.get_or_create(user=request.user)
        if not created:
            reconcile_wallet_balance(wallet, save=True)
        return Response(
            {
                "status": "ok",
                "created": created,
                **_wallet_payload(wallet),
            },
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class WalletDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallet, _ = Wallet.objects.get_or_create(user=request.user)
        reconcile_wallet_balance(wallet, save=True)
        return Response({"status": "ok", **_wallet_payload(wallet)}, status=status.HTTP_200_OK)


import logging
logger = logging.getLogger(__name__)

class SpotTradeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SpotTradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            result = place_order(
                user=request.user,
                symbol=data["symbol"],
                side=data["side"],
                capital=data.get("capital"),
                quantity=data.get("quantity"),
                leverage=Decimal("1"),
                trading_type="spot",
                order_type=data.get("order_type", "market"),
                price=data.get("price"),
                trigger_price=data.get("trigger_price"),
            )
        except Wallet.DoesNotExist:
            return Response(
                {"status": "error", "message": "Wallet not found. Create wallet first."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            logger.error(f"Error placing spot order for user {request.user.id}: {exc}", exc_info=True)
            return Response(
                {"status": "error", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "status": "ok",
                "filled": result["filled"],
                "order_id": result["order"].id,
                "position_id": result["position"].id if result["position"] else None,
                "capital": _format_decimal(result["capital"]),
                "requested_quantity": _format_decimal(result["requested_quantity"]),
                "entry_price": str(result["position"].entry_price) if result["position"] else None,
                "liquidation_price": str(result["position"].liquidation_price) if result["position"] else None,
            },
            status=status.HTTP_201_CREATED,
        )


class MarginTradeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = MarginTradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            result = place_order(
                user=request.user,
                symbol=data["symbol"],
                side=data["side"],
                capital=data.get("capital"),
                quantity=data.get("quantity"),
                leverage=data["leverage"],
                trading_type="margin",
                order_type=data.get("order_type", "market"),
                price=data.get("price"),
                trigger_price=data.get("trigger_price"),
            )
        except Wallet.DoesNotExist:
            return Response(
                {"status": "error", "message": "Wallet not found. Create wallet first."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            return Response(
                {"status": "error", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "status": "ok",
                "filled": result["filled"],
                "order_id": result["order"].id,
                "position_id": result["position"].id if result["position"] else None,
                "capital": _format_decimal(result["capital"]),
                "requested_quantity": _format_decimal(result["requested_quantity"]),
                "entry_price": str(result["position"].entry_price) if result["position"] else None,
                "liquidation_price": str(result["position"].liquidation_price) if result["position"] else None,
            },
            status=status.HTTP_201_CREATED,
        )


class FuturesTradeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = FuturesTradeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            result = place_order(
                user=request.user,
                symbol=data["symbol"],
                side=data["side"],
                capital=data.get("capital"),
                quantity=data.get("quantity"),
                leverage=data["leverage"],
                trading_type="futures",
                order_type=data.get("order_type", "market"),
                price=data.get("price"),
                trigger_price=data.get("trigger_price"),
            )
        except Wallet.DoesNotExist:
            return Response(
                {"status": "error", "message": "Wallet not found. Create wallet first."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            return Response(
                {"status": "error", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "status": "ok",
                "filled": result["filled"],
                "order_id": result["order"].id,
                "position_id": result["position"].id if result["position"] else None,
                "capital": _format_decimal(result["capital"]),
                "requested_quantity": _format_decimal(result["requested_quantity"]),
                "entry_price": str(result["position"].entry_price) if result["position"] else None,
                "liquidation_price": str(result["position"].liquidation_price) if result["position"] else None,
            },
            status=status.HTTP_201_CREATED,
        )


class PositionCloseAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ClosePositionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            position = close_position(
                position_id=serializer.validated_data["position_id"],
                user=request.user,
            )
        except Position.DoesNotExist:
            return Response(
                {"status": "error", "message": "Open position not found for this user."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception as exc:
            return Response(
                {"status": "error", "message": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        realized_pnl = format(position.realized_pnl.normalize(), "f")
        if "." in realized_pnl:
            realized_pnl = realized_pnl.rstrip("0").rstrip(".")
        if realized_pnl in {"-0", ""}:
            realized_pnl = "0"

        return Response(
            {"status": "ok", "realized_pnl": realized_pnl},
            status=status.HTTP_200_OK,
        )


class OpenPositionListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        process_pending_orders(user=request.user)
        positions = Position.objects.filter(user=request.user, status="open").order_by("-opened_at")
        data = [
            {
                "id": position.id,
                "symbol": position.symbol,
                "side": _public_side(position.side),
                "trading_type": position.trading_type,
                "entry_price": str(position.entry_price),
                "quantity": str(position.quantity),
                "leverage": str(position.leverage),
                "liquidation_price": str(position.liquidation_price),
                "opened_at": position.opened_at.isoformat(),
            }
            for position in positions
        ]
        return Response({"status": "ok", "positions": data}, status=status.HTTP_200_OK)


class OpenOrderListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        process_pending_orders(user=request.user)
        active_statuses = [STATUS_OPEN, STATUS_UNTRIGGERED]
        orders = Order.objects.filter(user=request.user, status__in=active_statuses).order_by("-created_at")
        data = [
            {
                "id": order.id,
                "symbol": order.symbol,
                "side": _public_side(order.side),
                "order_type": _public_order_type(order.order_type),
                "trading_type": order.trading_type,
                "price": str(order.price or ""),
                "trigger_price": str(order.trigger_price or ""),
                "quantity": _format_decimal(order.requested_quantity),
                "capital": _format_decimal(order.reserved_margin),
                "leverage": str(order.leverage),
                "status": order.status,
                "created_at": order.created_at.isoformat(),
            }
            for order in orders
        ]
        return Response({"status": "ok", "orders": data}, status=status.HTTP_200_OK)


class OrderCancelAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CancelOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = cancel_order(serializer.validated_data["order_id"], request.user)
        except Order.DoesNotExist:
            return Response({"status": "error", "message": "Pending order not found."}, status=404)
        except Exception as exc:
            return Response({"status": "error", "message": str(exc)}, status=400)
        return Response({"status": "ok", "order_id": order.id, "order_status": order.status}, status=200)
