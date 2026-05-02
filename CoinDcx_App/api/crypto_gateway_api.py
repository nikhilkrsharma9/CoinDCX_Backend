from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from decimal import Decimal, InvalidOperation
from urllib import error, parse, request as urllib_request

from django.db import transaction
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from CoinDcx_App.api.permissions import HasAdminAPIKey
from CoinDcx_App.constants import (
    WITHDRAWAL_STATUS_FAILED,
    WITHDRAWAL_STATUS_SENT,
    WITHDRAWAL_STATUS_PENDING,
    DEPOSIT_STATUS_FINISHED,
    TRANSACTION_REFUND,
    TRANSACTION_WITHDRAWAL,
    TRANSACTION_DEPOSIT
)
from CoinDcx_App.models import CryptoDeposit, CryptoWithdrawal, Wallet
from CoinDcx_App.services.wallet_service import reconcile_wallet_balance


logger = logging.getLogger(__name__)


DEFAULT_FEATURED_CURRENCIES = [
    {"symbol": "btc", "name": "Bitcoin", "network": "btc", "icon": "B", "color": "#f7931a"},
    {"symbol": "eth", "name": "Ethereum", "network": "erc20", "icon": "E", "color": "#627eea"},
    {"symbol": "usdttrc20", "name": "USDT TRC-20", "network": "trc20", "icon": "T", "color": "#26a17b"},
    {"symbol": "usdterc20", "name": "USDT ERC-20", "network": "erc20", "icon": "T", "color": "#1c7a5a"},
    {"symbol": "sol", "name": "Solana", "network": "sol", "icon": "S", "color": "#9945ff"},
    {"symbol": "xrp", "name": "XRP", "network": "xrp", "icon": "X", "color": "#346aa9"},
]

from CoinDcx_App.models import SystemSetting

def get_featured_currencies():
    import json
    val = SystemSetting.get_setting("FEATURED_CURRENCIES")
    if val:
        try:
            return json.loads(val)
        except:
            pass
    return DEFAULT_FEATURED_CURRENCIES

def _get_network(symbol: str) -> str:
    currencies = get_featured_currencies()
    return next((currency["network"] for currency in currencies if currency["symbol"] == symbol), "")


def _get_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def _get_nowpayments_base_url() -> str:
    use_sandbox = _get_env("NOWPAYMENTS_USE_SANDBOX", "true").lower() == "true"
    sandbox_url = _get_env("NOWPAYMENTS_SANDBOX_URL", "https://api-sandbox.nowpayments.io").rstrip("/")
    base_url = _get_env("NOWPAYMENTS_BASE_URL", "https://api.nowpayments.io").rstrip("/")
    return sandbox_url if use_sandbox else base_url


def _using_nowpayments_sandbox() -> bool:
    return _get_env("NOWPAYMENTS_USE_SANDBOX", "true").lower() == "true"


def _get_nowpayments_timeout_seconds() -> int:
    return int(_get_env("NOWPAYMENTS_TIMEOUT_SECONDS", "30"))


def _get_nowpayments_user_agent() -> str:
    return _get_env("NOWPAYMENTS_USER_AGENT", "CoinDCXBackend/1.0 (+NOWPayments)")


def _withdrawal_auto_submit_enabled() -> bool:
    enabled = _get_env("NOWPAYMENTS_WITHDRAWAL_AUTO_SUBMIT", "true").lower()
    if enabled in {"false", "0", "no", "off"}:
        return False
    return all(
        [
            _get_env("NOWPAYMENTS_API_KEY"),
            _get_env("NOWPAYMENTS_EMAIL"),
            _get_env("NOWPAYMENTS_PASSWORD"),
        ]
    )


def _get_ipn_callback_url(request) -> str:
    callback_url = _get_env("NOWPAYMENTS_IPN_CALLBACK_URL")
    if callback_url:
        return callback_url
    return request.build_absolute_uri(reverse("crypto-webhook"))


def _get_payout_ipn_callback_url(request) -> str:
    payout_callback_url = _get_env("NOWPAYMENTS_PAYOUT_IPN_CALLBACK_URL")
    if payout_callback_url:
        return payout_callback_url
    return _get_ipn_callback_url(request)


def _parse_decimal(value, field_name: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"Invalid {field_name}")


def _normalize_text(value) -> str:
    return "" if value is None else str(value).strip()


def _get_provider_headers() -> dict[str, str]:
    api_key = _get_env("NOWPAYMENTS_API_KEY")
    if not api_key:
        raise RuntimeError("NOWPayments API key is not configured")
    return {
        "x-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": _get_nowpayments_user_agent(),
    }


def _nowpayments_request(method: str, path: str, payload: dict | None = None, query: dict | None = None) -> dict:
    return _nowpayments_request_with_headers(method, path, headers=_get_provider_headers(), payload=payload, query=query)


def _nowpayments_request_with_headers(
    method: str,
    path: str,
    headers: dict[str, str],
    payload: dict | None = None,
    query: dict | None = None,
) -> dict:
    url = f"{_get_nowpayments_base_url()}{path}"
    if query:
        url = f"{url}?{parse.urlencode(query)}"

    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")

    req = urllib_request.Request(url=url, data=body, headers=headers, method=method.upper())
    try:
        with urllib_request.urlopen(req, timeout=_get_nowpayments_timeout_seconds()) as response:
            response_body = response.read().decode("utf-8")
    except error.HTTPError as exc:
        raw_error = exc.read().decode("utf-8", errors="replace")
        logger.warning("NOWPayments HTTP error %s on %s %s: %s", exc.code, method, path, raw_error)
        try:
            parsed_error = json.loads(raw_error) if raw_error else {}
        except json.JSONDecodeError:
            parsed_error = {"message": raw_error or "NOWPayments request failed"}
        raise RuntimeError(parsed_error.get("message") or parsed_error.get("error") or "NOWPayments request failed")
    except error.URLError as exc:
        logger.warning("NOWPayments network error on %s %s: %s", method, path, exc)
        raise RuntimeError("Unable to reach NOWPayments")

    try:
        return json.loads(response_body) if response_body else {}
    except json.JSONDecodeError as exc:
        logger.warning("NOWPayments returned invalid JSON on %s %s: %s", method, path, response_body)
        raise RuntimeError("NOWPayments returned an invalid response") from exc


def _get_payout_auth_headers() -> dict[str, str]:
    email = _get_env("NOWPAYMENTS_EMAIL")
    password = _get_env("NOWPAYMENTS_PASSWORD")
    if not email or not password:
        raise RuntimeError("NOWPayments payout credentials are not configured")

    auth_response = _nowpayments_request_with_headers(
        "POST",
        "/v1/auth",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": _get_nowpayments_user_agent(),
        },
        payload={
            "email": email,
            "password": password,
        },
    )
    token = _normalize_text(auth_response.get("token"))
    if not token:
        raise RuntimeError("NOWPayments payout auth token was not returned")

    headers = _get_provider_headers()
    headers["Authorization"] = f"Bearer {token}"
    return headers


def _submit_withdrawal_to_nowpayments(withdrawal: CryptoWithdrawal, request) -> CryptoWithdrawal:
    estimate_response = _nowpayments_request(
        "GET",
        "/v1/estimate",
        query={
            "amount": str(withdrawal.amount_usd),
            "currency_from": "usd",
            "currency_to": withdrawal.currency,
        },
    )
    estimated_amount = _parse_decimal(estimate_response.get("estimated_amount"), "estimated_amount")
    withdrawal.amount_crypto = estimated_amount

    payout_headers = _get_payout_auth_headers()
    payout_response = _nowpayments_request_with_headers(
        "POST",
        "/v1/payout",
        headers=payout_headers,
        payload={
            "ipn_callback_url": _get_payout_ipn_callback_url(request),
            "withdrawals": [
                {
                    "address": withdrawal.to_address,
                    "currency": withdrawal.currency,
                    "amount": str(estimated_amount),
                }
            ],
        },
    )
    payout_id = _normalize_text(payout_response.get("id") or payout_response.get("batch_withdrawal_id"))
    payout_status = _normalize_text(payout_response.get("status") or "created")
    payout_error = _normalize_text(payout_response.get("error"))
    payout_hash = _normalize_text(payout_response.get("hash"))

    payout_2fa_code = _get_env("NOWPAYMENTS_PAYOUT_2FA_CODE")
    if payout_id and payout_2fa_code:
        verify_response = _nowpayments_request_with_headers(
            "POST",
            f"/v1/payout/{payout_id}/verify",
            headers=payout_headers,
            payload={"verification_code": payout_2fa_code},
        )
        payout_status = _normalize_text(verify_response.get("status") or payout_status or "verifying")
        payout_error = _normalize_text(verify_response.get("error") or payout_error)
        payout_hash = _normalize_text(verify_response.get("hash") or payout_hash)

    withdrawal.nowpay_payout_id = payout_id
    return _sync_withdrawal_from_provider(
        withdrawal,
        {
            "id": payout_id,
            "status": payout_status,
            "error": payout_error,
            "hash": payout_hash,
        },
    )


def _map_payout_status(provider_status: str) -> str:
    normalized = _normalize_text(provider_status).upper()
    if normalized in {"FINISHED"}:
        return WITHDRAWAL_STATUS_SENT
    if normalized in {"REJECTED", "REJECTED_NOT_CHECKED", "FAILED", "CANCELLED"}:
        return WITHDRAWAL_STATUS_FAILED
    return WITHDRAWAL_STATUS_PENDING


def _sync_withdrawal_from_provider(withdrawal: CryptoWithdrawal, provider_payload: dict) -> CryptoWithdrawal:
    provider_status = _normalize_text(provider_payload.get("status")) or _normalize_text(provider_payload.get("payment_status"))
    if provider_status:
        withdrawal.nowpay_payout_status = provider_status
        withdrawal.status = _map_payout_status(provider_status)

    provider_id = _normalize_text(provider_payload.get("id") or provider_payload.get("batch_withdrawal_id"))
    if provider_id:
        withdrawal.nowpay_payout_id = provider_id

    payout_hash = _normalize_text(provider_payload.get("hash") or provider_payload.get("txhash"))
    if payout_hash:
        withdrawal.txhash = payout_hash

    payout_error = _normalize_text(provider_payload.get("error"))
    if payout_error:
        withdrawal.nowpay_payout_error = payout_error

    if not withdrawal.wallet_released:
        from CoinDcx_App.services.wallet_service import record_transaction
        if withdrawal.status == WITHDRAWAL_STATUS_FAILED:
            wallet = Wallet.objects.select_for_update().get(user=withdrawal.user)
            wallet.locked_balance -= withdrawal.total_deducted_usd
            wallet.available_balance += withdrawal.total_deducted_usd
            reconcile_wallet_balance(wallet)
            wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])
            
            record_transaction(
                user=withdrawal.user,
                amount=withdrawal.total_deducted_usd,
                transaction_type=TRANSACTION_REFUND,
                balance_after=wallet.balance,
                description=f"Refunded failed {withdrawal.currency.upper()} withdrawal",
                reference_id=str(withdrawal.id)
            )
            withdrawal.wallet_released = True
        elif withdrawal.status == WITHDRAWAL_STATUS_SENT:
            wallet = Wallet.objects.select_for_update().get(user=withdrawal.user)
            wallet.locked_balance -= withdrawal.total_deducted_usd
            # Total balance will decrease as locked_balance is removed without adding back to available
            reconcile_wallet_balance(wallet)
            wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])
            
            record_transaction(
                user=withdrawal.user,
                amount=-withdrawal.total_deducted_usd,
                transaction_type=TRANSACTION_WITHDRAWAL,
                balance_after=wallet.balance,
                description=f"Completed {withdrawal.currency.upper()} withdrawal",
                reference_id=str(withdrawal.id)
            )
            withdrawal.wallet_released = True

    withdrawal.save()
    return withdrawal


def _sync_deposit_from_provider(deposit: CryptoDeposit, provider_payload: dict) -> CryptoDeposit:
    payment_status = _normalize_text(provider_payload.get("payment_status") or provider_payload.get("pay_status")) or deposit.status
    deposit.status = payment_status

    pay_address = _normalize_text(provider_payload.get("pay_address"))
    if pay_address:
        deposit.pay_address = pay_address

    pay_amount = provider_payload.get("pay_amount")
    if pay_amount not in (None, ""):
        try:
            deposit.pay_amount = _parse_decimal(pay_amount, "pay_amount")
        except ValueError:
            logger.warning("Invalid pay_amount from NOWPayments for payment %s: %r", deposit.nowpay_payment_id, pay_amount)

    actually_paid = provider_payload.get("actually_paid")
    if actually_paid not in (None, ""):
        try:
            deposit.actually_paid = _parse_decimal(actually_paid, "actually_paid")
        except ValueError:
            logger.warning("Invalid actually_paid from NOWPayments for payment %s: %r", deposit.nowpay_payment_id, actually_paid)

    outcome_amount = provider_payload.get("outcome_amount")
    if outcome_amount not in (None, ""):
        try:
            deposit.outcome_amount = _parse_decimal(outcome_amount, "outcome_amount")
        except ValueError:
            logger.warning("Invalid outcome_amount from NOWPayments for payment %s: %r", deposit.nowpay_payment_id, outcome_amount)

    txhash = _normalize_text(
        provider_payload.get("payin_hash")
        or provider_payload.get("purchase_id")
        or provider_payload.get("txhash")
    )
    if txhash:
        deposit.txhash = txhash

    if payment_status == DEPOSIT_STATUS_FINISHED and not deposit.wallet_credited:
        from CoinDcx_App.services.wallet_service import record_transaction
        wallet, _ = Wallet.objects.get_or_create(user=deposit.user)
        wallet.available_balance += deposit.price_amount
        reconcile_wallet_balance(wallet)
        wallet.save(update_fields=["balance", "available_balance", "updated_at"])
        
        record_transaction(
            user=deposit.user,
            amount=deposit.price_amount,
            transaction_type=TRANSACTION_DEPOSIT,
            balance_after=wallet.balance,
            description=f"Crypto deposit finished ({deposit.pay_currency.upper()})",
            reference_id=str(deposit.id)
        )
        deposit.wallet_credited = True
        deposit.credited_at = timezone.now()

    deposit.save()
    return deposit


def _verify_ipn_signature(raw_body: bytes, signature: str) -> bool:
    ipn_secret = _get_env("NOWPAYMENTS_IPN_SECRET")
    if not ipn_secret:
        return True
    if not signature:
        return False
    expected_signature = hmac.new(
        ipn_secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(signature, expected_signature)


class CryptoCurrenciesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        currencies = get_featured_currencies()
        enabled_currencies = [c for c in currencies if c.get("enabled") != False]
        return Response({"status": "ok", "currencies": enabled_currencies})


class CryptoEstimateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        amount = request.query_params.get("amount", "100")
        currency_to = (request.query_params.get("currency_to") or "btc").lower().strip()

        try:
            amount_decimal = _parse_decimal(amount, "amount")
        except ValueError as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if amount_decimal <= 0:
            return Response({"status": "error", "message": "amount must be positive"}, status=status.HTTP_400_BAD_REQUEST)

        if not _get_network(currency_to):
            return Response({"status": "error", "message": "Unsupported currency"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            provider_response = _nowpayments_request(
                "GET",
                "/v1/estimate",
                query={
                    "amount": str(amount_decimal),
                    "currency_from": "usd",
                    "currency_to": currency_to,
                },
            )
        except (RuntimeError, ValueError) as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        estimated_amount = provider_response.get("estimated_amount")
        if estimated_amount in (None, ""):
            return Response(
                {"status": "error", "message": "NOWPayments did not return an estimated amount"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        return Response(
            {
                "status": "ok",
                "currency_from": "usd",
                "currency_to": currency_to,
                "price_amount": str(amount_decimal),
                "estimated_amount": str(estimated_amount),
                "provider": "nowpayments",
                "sandbox": _using_nowpayments_sandbox(),
            }
        )


class CryptoDepositCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        currency = (request.data.get("currency") or "").lower().strip()
        amount_usd = request.data.get("amount_usd")
        if not currency or amount_usd in (None, ""):
            return Response(
                {"status": "error", "message": "currency and amount_usd are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            amount_usd = _parse_decimal(amount_usd, "amount_usd")
        except ValueError as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if amount_usd <= 0:
            return Response({"status": "error", "message": "amount_usd must be positive"}, status=status.HTTP_400_BAD_REQUEST)

        network = _get_network(currency)
        if not network:
            return Response({"status": "error", "message": "Unsupported currency"}, status=status.HTTP_400_BAD_REQUEST)

        order_id = f"{request.user.pk}-{timezone.now().strftime('%Y%m%d%H%M%S%f')}"
        payload = {
            "price_amount": str(amount_usd),
            "price_currency": "usd",
            "pay_currency": currency,
            "ipn_callback_url": _get_ipn_callback_url(request),
            "order_id": order_id,
            "order_description": f"CoinDCX deposit for user {request.user.pk}",
        }

        try:
            provider_response = _nowpayments_request("POST", "/v1/payment", payload=payload)
        except (RuntimeError, ValueError) as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        payment_id = _normalize_text(provider_response.get("payment_id"))
        pay_address = _normalize_text(provider_response.get("pay_address"))
        if not payment_id or not pay_address:
            return Response(
                {"status": "error", "message": "NOWPayments returned an incomplete payment response"},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        deposit = CryptoDeposit.objects.create(
            user=request.user,
            nowpay_payment_id=payment_id,
            pay_currency=currency,
            pay_amount=_parse_decimal(provider_response.get("pay_amount") or "0", "pay_amount"),
            pay_address=pay_address,
            network=network,
            price_currency=_normalize_text(provider_response.get("price_currency") or "usd").lower(),
            price_amount=_parse_decimal(provider_response.get("price_amount") or amount_usd, "price_amount"),
            status=_normalize_text(provider_response.get("payment_status") or "waiting"),
        )

        return Response(
            {
                "status": "ok",
                "payment_id": deposit.nowpay_payment_id,
                "pay_address": deposit.pay_address,
                "pay_currency": deposit.pay_currency.upper(),
                "pay_amount": str(deposit.pay_amount),
                "network": deposit.network,
                "payment_status": deposit.status,
                "provider": "nowpayments",
                "sandbox": _using_nowpayments_sandbox(),
            },
            status=status.HTTP_201_CREATED,
        )


class CryptoDepositStatusAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, payment_id):
        try:
            deposit = CryptoDeposit.objects.get(nowpay_payment_id=payment_id, user=request.user)
        except CryptoDeposit.DoesNotExist:
            return Response({"status": "error", "message": "Deposit not found"}, status=status.HTTP_404_NOT_FOUND)

        try:
            provider_response = _nowpayments_request("GET", f"/v1/payment/{payment_id}")
        except RuntimeError as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        deposit = _sync_deposit_from_provider(deposit, provider_response)

        return Response(
            {
                "status": "ok",
                "payment_id": deposit.nowpay_payment_id,
                "payment_status": deposit.status,
                "wallet_credited": deposit.wallet_credited,
                "amount_usd": str(deposit.price_amount),
                "currency": deposit.pay_currency.upper(),
                "address": deposit.pay_address,
                "actually_paid": str(deposit.actually_paid),
                "provider": "nowpayments",
                "sandbox": _using_nowpayments_sandbox(),
            }
        )


class CryptoDepositHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        deposits = CryptoDeposit.objects.filter(user=request.user).order_by("-created_at")[:50]
        return Response(
            {
                "status": "ok",
                "deposits": [
                    {
                        "id": item.id,
                        "payment_id": item.nowpay_payment_id,
                        "currency": item.pay_currency.upper(),
                        "amount_usd": str(item.price_amount),
                        "status": item.status,
                        "wallet_credited": item.wallet_credited,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in deposits
                ],
            }
        )


class CryptoDepositCompleteAPIView(APIView):
    """
    Internal/Admin view to manually mark a deposit as finished.
    Useful for testing or recovering from missed webhooks.
    """
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        payment_id = request.data.get("payment_id")
        if not payment_id:
            return Response({"status": "error", "message": "payment_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            deposit = CryptoDeposit.objects.select_for_update().get(nowpay_payment_id=payment_id)
        except CryptoDeposit.DoesNotExist:
            return Response({"status": "error", "message": "Deposit not found"}, status=status.HTTP_404_NOT_FOUND)

        if deposit.status == "finished" and deposit.wallet_credited:
            return Response({"status": "ok", "message": "Deposit already completed"})

        # Mock a successful provider response
        provider_payload = {
            "payment_status": "finished",
            "pay_address": deposit.pay_address,
            "pay_amount": str(deposit.pay_amount),
            "actually_paid": str(deposit.pay_amount),
            "outcome_amount": str(deposit.pay_amount),
        }
        _sync_deposit_from_provider(deposit, provider_payload)

        return Response({"status": "ok", "payment_status": "finished", "wallet_credited": True})


class CryptoWithdrawCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        currency = (request.data.get("currency") or "").lower().strip()
        to_address = (request.data.get("to_address") or "").strip()
        amount_usd = request.data.get("amount_usd")
        if not currency or not to_address or amount_usd in (None, ""):
            return Response(
                {"status": "error", "message": "currency, to_address and amount_usd are required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            amount_usd = _parse_decimal(amount_usd, "amount_usd")
        except ValueError as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        network = _get_network(currency)
        if not network:
            return Response({"status": "error", "message": "Unsupported currency"}, status=status.HTTP_400_BAD_REQUEST)

        wallet, _ = Wallet.objects.select_for_update().get_or_create(user=request.user)
        
        from ..models import SystemSetting
        fee_percent_str = SystemSetting.get_setting("WITHDRAWAL_FEE_PERCENT", "0.5")
        fixed_fee_str = SystemSetting.get_setting("WITHDRAWAL_FIXED_FEE", "0.00")
        fee_percent = Decimal(fee_percent_str) / Decimal("100")
        fixed_fee = Decimal(fixed_fee_str)
        
        fee = (amount_usd * fee_percent + fixed_fee).quantize(Decimal("0.0001"))
        total_deducted = amount_usd + fee
        if wallet.available_balance < total_deducted:
            return Response({"status": "error", "message": "Insufficient balance"}, status=status.HTTP_400_BAD_REQUEST)

        wallet.available_balance -= total_deducted
        wallet.locked_balance += total_deducted
        reconcile_wallet_balance(wallet)
        wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])

        withdrawal = CryptoWithdrawal.objects.create(
            user=request.user,
            currency=currency,
            network=network,
            to_address=to_address,
            amount_usd=amount_usd,
            fee_usd=fee,
            total_deducted_usd=total_deducted,
            status="pending",
        )

        auto_submitted = False
        if _withdrawal_auto_submit_enabled():
            try:
                withdrawal = _submit_withdrawal_to_nowpayments(withdrawal, request)
                auto_submitted = True
            except (RuntimeError, ValueError) as exc:
                wallet.available_balance += total_deducted
                wallet.locked_balance -= total_deducted
                reconcile_wallet_balance(wallet)
                wallet.save(update_fields=["balance", "available_balance", "locked_balance", "updated_at"])
                withdrawal.status = "failed"
                withdrawal.nowpay_payout_error = str(exc)
                withdrawal.wallet_released = True
                withdrawal.save(update_fields=["status", "nowpay_payout_error", "wallet_released", "updated_at"])
                return Response({"status": "error", "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(
            {
                "status": "ok",
                "withdrawal_id": withdrawal.id,
                "currency": withdrawal.currency.upper(),
                "network": withdrawal.network,
                "amount_usd": str(withdrawal.amount_usd),
                "amount_crypto": str(withdrawal.amount_crypto) if withdrawal.amount_crypto is not None else None,
                "fee_usd": str(withdrawal.fee_usd),
                "total_deducted": str(withdrawal.total_deducted_usd),
                "withdrawal_status": withdrawal.status,
                "payout_status": withdrawal.nowpay_payout_status,
                "payout_id": withdrawal.nowpay_payout_id,
                "txhash": withdrawal.txhash,
                "provider": "nowpayments" if auto_submitted else None,
                "sandbox": _using_nowpayments_sandbox() if auto_submitted else None,
            },
            status=status.HTTP_201_CREATED,
        )


class CryptoWithdrawApproveAPIView(APIView):
    """
    Admin view to approve a withdrawal and broadcast it to NOWPayments.
    """
    permission_classes = [HasAdminAPIKey]

    @transaction.atomic
    def post(self, request):
        withdrawal_id = request.data.get("withdrawal_id")
        if not withdrawal_id:
            return Response({"status": "error", "message": "withdrawal_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            withdrawal = CryptoWithdrawal.objects.select_for_update().get(id=withdrawal_id)
        except CryptoWithdrawal.DoesNotExist:
            return Response({"status": "error", "message": "Withdrawal not found"}, status=status.HTTP_404_NOT_FOUND)

        if withdrawal.status != "pending":
            return Response({"status": "error", "message": f"Withdrawal is in {withdrawal.status} status, cannot approve"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            withdrawal = _submit_withdrawal_to_nowpayments(withdrawal, request)
        except (RuntimeError, ValueError) as exc:
            return Response({"status": "error", "message": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        return Response(
            {
                "status": "ok",
                "withdrawal_id": withdrawal.id,
                "withdrawal_status": withdrawal.status,
                "payout_status": withdrawal.nowpay_payout_status,
                "payout_id": withdrawal.nowpay_payout_id,
                "txhash": withdrawal.txhash,
            }
        )


class CryptoWithdrawHistoryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        withdrawals = CryptoWithdrawal.objects.filter(user=request.user).order_by("-created_at")[:50]
        return Response(
            {
                "status": "ok",
                "withdrawals": [
                    {
                        "id": item.id,
                        "currency": item.currency.upper(),
                        "network": item.network,
                        "amount_usd": str(item.amount_usd),
                        "amount_crypto": str(item.amount_crypto) if item.amount_crypto is not None else None,
                        "fee_usd": str(item.fee_usd),
                        "status": item.status,
                        "payout_status": item.nowpay_payout_status,
                        "payout_id": item.nowpay_payout_id,
                        "txhash": item.txhash,
                        "created_at": item.created_at.isoformat(),
                    }
                    for item in withdrawals
                ],
            }
        )


class CryptoWebhookAPIView(APIView):
    authentication_classes = []
    permission_classes = []

    @transaction.atomic
    def post(self, request):
        signature = request.headers.get("x-nowpayments-sig", "")
        if not _verify_ipn_signature(request.body, signature):
            return Response({"status": "error", "message": "Invalid webhook signature"}, status=status.HTTP_403_FORBIDDEN)

        batch_withdrawal_id = request.data.get("batch_withdrawal_id") or request.data.get("id")
        payout_status = request.data.get("status")
        if batch_withdrawal_id and payout_status:
            try:
                withdrawal = CryptoWithdrawal.objects.select_for_update().get(nowpay_payout_id=str(batch_withdrawal_id))
            except CryptoWithdrawal.DoesNotExist:
                return Response({"status": "error", "message": "Withdrawal not found"}, status=status.HTTP_404_NOT_FOUND)

            _sync_withdrawal_from_provider(withdrawal, request.data)
            return Response({"status": "ok"})

        payment_id = request.data.get("payment_id")
        payment_status = request.data.get("payment_status")
        if not payment_id or not payment_status:
            return Response({"status": "error", "message": "Missing payment_id or payment_status"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            deposit = CryptoDeposit.objects.select_for_update().get(nowpay_payment_id=payment_id)
        except CryptoDeposit.DoesNotExist:
            return Response({"status": "error", "message": "Deposit not found"}, status=status.HTTP_404_NOT_FOUND)

        _sync_deposit_from_provider(deposit, request.data)
        return Response({"status": "ok"})
