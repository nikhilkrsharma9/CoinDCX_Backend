import os

from django.urls import reverse
from rest_framework.test import APITestCase
from unittest.mock import patch
from contextlib import ExitStack


class ExchangeAPITests(APITestCase):
    user_id = "demo-user"
    admin_key = "coindcx-admin-demo"

    def auth_headers(self):
        return {"HTTP_X_USER_ID": self.user_id, "HTTP_X_CRM_SLUG": "public"}

    def admin_headers(self):
        return {"HTTP_X_ADMIN_KEY": self.admin_key}

    def live_price_patch(self):
        stack = ExitStack()
        live_prices = {"BTCINR": {"price": 7000000.0}}
        stack.enter_context(patch("CoinDcx_App.selectors.price_selectors.get_all_prices", return_value=live_prices))
        stack.enter_context(patch("CoinDcx_App.api.exchange_api.get_all_prices", return_value=live_prices))
        stack.enter_context(patch("CoinDcx_App.api.exchange_api.get_price_for_symbol", return_value=7000000.0))
        return stack

    def test_header_auth_and_session(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        session_response = self.client.get(reverse("api-session"), **self.auth_headers())
        self.assertEqual(session_response.status_code, 200)
        self.assertEqual(session_response.data["user"]["username"], f"public__{self.user_id}")

    def test_trade_flow_creates_order_and_position(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        with self.live_price_patch():
            trade_response = self.client.post(
                reverse("trade-spot"),
                {"symbol": "BTCINR", "side": "buy", "capital": "10000"},
                format="json",
                **self.auth_headers(),
            )
        self.assertEqual(trade_response.status_code, 201)
        self.assertEqual(trade_response.data["requested_quantity"], "0.00142857")

        order_response = self.client.get(reverse("order-history"), **self.auth_headers())
        self.assertEqual(order_response.status_code, 200)
        self.assertEqual(len(order_response.data["orders"]), 1)
        self.assertEqual(order_response.data["orders"][0]["side"], "buy")
        self.assertEqual(order_response.data["orders"][0]["order_type"], "market_order")

        position_response = self.client.get(reverse("position-list-open"), **self.auth_headers())
        self.assertEqual(position_response.status_code, 200)
        self.assertEqual(len(position_response.data["positions"]), 1)
        self.assertEqual(position_response.data["positions"][0]["side"], "buy")

    def test_limit_order_can_stay_pending_and_be_cancelled(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        order_response = self.client.post(
            reverse("trade-spot"),
            {"symbol": "BTCINR", "side": "buy", "capital": "1000", "order_type": "limit", "price": "1.005"},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(order_response.status_code, 201)
        self.assertFalse(order_response.data["filled"])

        open_orders = self.client.get(reverse("order-list-open"), **self.auth_headers())
        self.assertEqual(open_orders.status_code, 200)
        self.assertEqual(len(open_orders.data["orders"]), 1)

        cancel_response = self.client.post(
            reverse("order-cancel"),
            {"order_id": open_orders.data["orders"][0]["id"]},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(cancel_response.status_code, 200)
        self.assertEqual(cancel_response.data["order_status"], "cancelled")

    def test_stop_market_order_can_stay_pending(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        response = self.client.post(
            reverse("trade-futures"),
            {
                "symbol": "BTCINR",
                "side": "sell",
                "capital": "1000",
                "leverage": "2",
                "order_type": "stop_market",
                "trigger_price": "1.00",
            },
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data["filled"])

        open_orders = self.client.get(reverse("order-list-open"), **self.auth_headers())
        self.assertEqual(open_orders.status_code, 200)
        self.assertEqual(open_orders.data["orders"][0]["order_type"], "stop_market")
        self.assertEqual(open_orders.data["orders"][0]["side"], "sell")
        self.assertEqual(open_orders.data["orders"][0]["status"], "untriggered")

    def test_stop_limit_transitions_to_open_after_trigger(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        create_response = self.client.post(
            reverse("trade-futures"),
            {
                "symbol": "BTCINR",
                "side": "buy",
                "capital": "1000",
                "leverage": "2",
                "order_type": "stop_limit",
                "trigger_price": "6100000.00",
                "price": "6000000.00",
            },
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(create_response.status_code, 201)
        self.assertFalse(create_response.data["filled"])

        open_orders = self.client.get(reverse("order-list-open"), **self.auth_headers())
        self.assertEqual(open_orders.status_code, 200)
        self.assertEqual(len(open_orders.data["orders"]), 1)
        self.assertEqual(open_orders.data["orders"][0]["status"], "open")
        self.assertEqual(open_orders.data["orders"][0]["order_type"], "stop_limit")

    def test_spot_rejects_stop_orders_and_sell_side(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        stop_response = self.client.post(
            reverse("trade-spot"),
            {"symbol": "BTCINR", "side": "buy", "capital": "1000", "order_type": "stop_market", "trigger_price": "6200000.00"},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(stop_response.status_code, 400)

        sell_response = self.client.post(
            reverse("trade-spot"),
            {"symbol": "BTCINR", "side": "sell", "capital": "1000"},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(sell_response.status_code, 400)
        self.assertIn("Spot only supports buy-side", sell_response.data["message"])

    def test_futures_allows_high_leverage(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        response = self.client.post(
            reverse("trade-futures"),
            {"symbol": "BTCINR", "side": "buy", "capital": "1000", "leverage": "50"},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "ok")

    def test_quantity_based_spot_order_is_supported(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        with self.live_price_patch():
            response = self.client.post(
                reverse("trade-spot"),
                {"symbol": "BTCINR", "side": "buy", "quantity": "0.00200000"},
                format="json",
                **self.auth_headers(),
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["capital"], "14000.00000000")
        self.assertEqual(response.data["requested_quantity"], "0.00200000")

    def test_quantity_based_futures_order_is_supported(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        with self.live_price_patch():
            response = self.client.post(
                reverse("trade-futures"),
                {"symbol": "BTCINR", "side": "buy", "quantity": "0.00200000", "leverage": "2"},
                format="json",
                **self.auth_headers(),
            )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["capital"], "7000.00000000")
        self.assertEqual(response.data["requested_quantity"], "0.00200000")

    def test_trade_request_rejects_capital_and_quantity_together(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(reverse("wallet-add-balance"), {"amount": "100000"}, format="json", **self.auth_headers())

        response = self.client.post(
            reverse("trade-spot"),
            {"symbol": "BTCINR", "side": "buy", "capital": "1000", "quantity": "0.002"},
            format="json",
            **self.auth_headers(),
        )
        self.assertEqual(response.status_code, 400)

    def test_crypto_deposit_and_withdrawal_lifecycle(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )

        with patch("CoinDcx_App.api.crypto_gateway_api._nowpayments_request") as mock_req, \
             patch("CoinDcx_App.api.crypto_gateway_api._nowpayments_request_with_headers") as mock_req_headers, \
             patch("CoinDcx_App.api.crypto_gateway_api._get_payout_auth_headers", return_value={"Authorization": "Bearer mock_token"}):
            
            # Mock responses for deposit creation and estimate
            mock_req.side_effect = lambda method, path, payload=None, query=None: {
                "/v1/payment": {
                    "payment_id": "mock_pay_123",
                    "pay_address": "mock_addr",
                    "pay_amount": "0.01",
                    "payment_status": "waiting",
                    "price_amount": "500",
                    "price_currency": "usd"
                },
                "/v1/estimate": {"estimated_amount": "0.002"},
            }.get(path, {})

            # Mock responses for auth and payout
            mock_req_headers.side_effect = lambda method, path, headers, payload=None, query=None: {
                "/v1/auth": {"token": "mock_token"},
                "/v1/payout": {
                    "id": "mock_payout_456",
                    "status": "FINISHED",
                    "hash": "mock_tx_hash"
                },
            }.get(path, {})

            deposit_response = self.client.post(
                reverse("crypto-deposit-create"),
                {"currency": "btc", "amount_usd": "500"},
                format="json",
                **self.auth_headers(),
            )
            self.assertEqual(deposit_response.status_code, 201)
            payment_id = deposit_response.data["payment_id"]

            complete_response = self.client.post(
                reverse("crypto-deposit-complete"),
                {"payment_id": payment_id},
                format="json",
                **self.auth_headers(),
            )
            self.assertEqual(complete_response.status_code, 200)

            wallet_response = self.client.get(reverse("wallet-detail"), **self.auth_headers())
            self.assertEqual(wallet_response.data["balance"], "500.00000000")

            withdrawal_response = self.client.post(
                reverse("crypto-withdraw-create"),
                {"currency": "btc", "to_address": "mockbtcaddress", "amount_usd": "100"},
                format="json",
                **self.auth_headers(),
            )
            self.assertEqual(withdrawal_response.status_code, 201)

            approve_response = self.client.post(
                reverse("crypto-withdraw-approve"),
                {"withdrawal_id": withdrawal_response.data["withdrawal_id"]},
                format="json",
                **self.admin_headers(),
            )
            self.assertEqual(approve_response.status_code, 200)
            self.assertEqual(approve_response.data["withdrawal_status"], "sent")

            # Verify wallet after withdrawal (100 + 0.5 fee = 100.5 deducted)
            # 500 - 100.5 = 399.5
            wallet_after = self.client.get(reverse("wallet-detail"), **self.auth_headers())
            self.assertEqual(wallet_after.data["balance"], "399.50000000")

    def test_withdraw_create_auto_submits_to_nowpayments_when_credentials_exist(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )

        with patch.dict(
            os.environ,
            {
                "NOWPAYMENTS_API_KEY": "test-api-key",
                "NOWPAYMENTS_EMAIL": "ops@example.com",
                "NOWPAYMENTS_PASSWORD": "secret",
                "NOWPAYMENTS_WITHDRAWAL_AUTO_SUBMIT": "true",
            },
            clear=False,
        ), patch("CoinDcx_App.api.crypto_gateway_api._nowpayments_request") as mock_req, patch(
            "CoinDcx_App.api.crypto_gateway_api._nowpayments_request_with_headers"
        ) as mock_req_headers, patch(
            "CoinDcx_App.api.crypto_gateway_api._get_payout_auth_headers",
            return_value={"Authorization": "Bearer mock_token"},
        ):
            self.client.post(reverse("wallet-add-balance"), {"amount": "500"}, format="json", **self.auth_headers())

            mock_req.side_effect = lambda method, path, payload=None, query=None: {
                "/v1/estimate": {"estimated_amount": "0.002"},
            }.get(path, {})
            mock_req_headers.side_effect = lambda method, path, headers, payload=None, query=None: {
                "/v1/payout": {
                    "id": "mock_payout_456",
                    "status": "FINISHED",
                    "hash": "mock_tx_hash",
                },
            }.get(path, {})

            response = self.client.post(
                reverse("crypto-withdraw-create"),
                {"currency": "btc", "to_address": "mockbtcaddress", "amount_usd": "100"},
                format="json",
                **self.auth_headers(),
            )

            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.data["withdrawal_status"], "sent")
            self.assertEqual(response.data["payout_id"], "mock_payout_456")
            self.assertEqual(response.data["txhash"], "mock_tx_hash")

            wallet_after = self.client.get(reverse("wallet-detail"), **self.auth_headers())
            self.assertEqual(wallet_after.data["balance"], "399.50000000")

    def test_withdraw_create_rolls_back_wallet_when_auto_submit_fails(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "Public CRM", "slug": "public", "api_key": "public-demo-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )

        with patch.dict(
            os.environ,
            {
                "NOWPAYMENTS_API_KEY": "test-api-key",
                "NOWPAYMENTS_EMAIL": "ops@example.com",
                "NOWPAYMENTS_PASSWORD": "secret",
                "NOWPAYMENTS_WITHDRAWAL_AUTO_SUBMIT": "true",
            },
            clear=False,
        ), patch(
            "CoinDcx_App.api.crypto_gateway_api._submit_withdrawal_to_nowpayments",
            side_effect=RuntimeError("Provider outage"),
        ):
            self.client.post(reverse("wallet-add-balance"), {"amount": "500"}, format="json", **self.auth_headers())

            response = self.client.post(
                reverse("crypto-withdraw-create"),
                {"currency": "btc", "to_address": "mockbtcaddress", "amount_usd": "100"},
                format="json",
                **self.auth_headers(),
            )

            self.assertEqual(response.status_code, 502)
            self.assertEqual(response.data["message"], "Provider outage")

            wallet_after = self.client.get(reverse("wallet-detail"), **self.auth_headers())
            self.assertEqual(wallet_after.data["balance"], "500.00000000")

    def test_admin_endpoints_and_schema_docs(self):
        crm_response = self.client.post(
            reverse("admin-crm-clients"),
            {"name": "CRM One", "slug": "crm-one", "api_key": "crm-one-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.assertEqual(crm_response.status_code, 201)

        seed_response = self.client.post(
            reverse("admin-seed-user"),
            {"userid": "admin-seeded", "balance": "25000", "crm_slug": "crm-one"},
            format="json",
            **self.admin_headers(),
        )
        self.assertEqual(seed_response.status_code, 200)

        summary_response = self.client.get(reverse("admin-summary"), **self.admin_headers())
        self.assertEqual(summary_response.status_code, 200)
        self.assertGreaterEqual(summary_response.data["users"], 1)

        users_response = self.client.get(reverse("admin-users"), **self.admin_headers())
        self.assertEqual(users_response.status_code, 200)
        self.assertTrue(any(user["userid"] == "admin-seeded" for user in users_response.data["users"]))

        crm_list_response = self.client.get(reverse("admin-crm-clients"), **self.admin_headers())
        self.assertEqual(crm_list_response.status_code, 200)
        self.assertTrue(any(client["slug"] == "crm-one" for client in crm_list_response.data["crm_clients"]))

        schema_response = self.client.get(reverse("api-schema"))
        self.assertEqual(schema_response.status_code, 200)

    def test_same_userid_is_isolated_per_crm(self):
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "CRM A", "slug": "crm-a", "api_key": "crm-a-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )
        self.client.post(
            reverse("admin-crm-clients"),
            {"name": "CRM B", "slug": "crm-b", "api_key": "crm-b-key", "is_active": True},
            format="json",
            **self.admin_headers(),
        )

        self.client.post(
            reverse("wallet-add-balance"),
            {"amount": "1000"},
            format="json",
            HTTP_X_USER_ID="shared-user",
            HTTP_X_CRM_SLUG="crm-a",
        )

        crm_b_wallet = self.client.get(
            reverse("wallet-detail"),
            HTTP_X_USER_ID="shared-user",
            HTTP_X_CRM_SLUG="crm-b",
        )
        self.assertEqual(crm_b_wallet.status_code, 200)
        self.assertEqual(crm_b_wallet.data["balance"], "0E-8")

    def test_market_endpoints_use_live_selector_prices(self):
        with self.live_price_patch():
            markets_response = self.client.get(reverse("markets-list"))
            self.assertEqual(markets_response.status_code, 200)
            btc_market = next(item for item in markets_response.data["markets"] if item["symbol"] == "BTCINR")
            self.assertEqual(btc_market["last_price"], "7000000.0")

            ticker_response = self.client.get(reverse("market-ticker", args=["BTCINR"]))
            self.assertEqual(ticker_response.status_code, 200)
            self.assertEqual(ticker_response.data["ticker"]["last_price"], "7000000.0")
