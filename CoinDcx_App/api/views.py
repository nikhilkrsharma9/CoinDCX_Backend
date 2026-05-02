import redis
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from CoinDcx_App.selectors.price_selectors import get_all_prices


class PriceFeedAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        """Return all ref_price:* keys from Redis."""
        try:
            prices = get_all_prices()
            return Response({"status": "ok", "prices": prices}, status=status.HTTP_200_OK)
        except redis.ConnectionError:
            return Response(
                {"status": "error", "message": "Redis not available", "prices": {}},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except Exception as exc:
            return Response(
                {"status": "error", "message": str(exc), "prices": {}},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
