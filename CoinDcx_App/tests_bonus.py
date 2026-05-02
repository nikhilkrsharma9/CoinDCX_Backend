from decimal import Decimal
from django.test import TestCase
from django.contrib.auth import get_user_model
from CoinDcx_App.models import Position, Wallet, Profile
from CoinDcx_App.services.position_service import close_position
from unittest.mock import patch

User = get_user_model()

class TradeProfitBonusTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser", password="password")
        self.profile, _ = Profile.objects.get_or_create(user=self.user)
        self.wallet = Wallet.objects.create(user=self.user, balance=Decimal("1000"), available_balance=Decimal("1000"))

    @patch("CoinDcx_App.services.position_service.calculate_unrealized_pnl")
    def test_trade_profit_bonus_applied(self, mock_pnl):
        # Set bonus to 10%
        self.profile.trade_profit_bonus_percentage = Decimal("10.00")
        self.profile.save()

        # Create a position
        position = Position.objects.create(
            user=self.user,
            symbol="BTCINR",
            side="long",
            trading_type="spot",
            entry_price=Decimal("50000"),
            quantity=Decimal("1"),
            leverage=Decimal("1"),
            margin=Decimal("50000"),
            liquidation_price=Decimal("0"),
            status="open"
        )
        
        # Mock a profit of 1000
        mock_pnl.return_value = Decimal("1000")

        # Close position
        close_position(position.id, self.user)

        # Reload wallet and position
        self.wallet.refresh_from_db()
        position.refresh_from_db()

        # Expected bonus = 1000 * 10% = 100
        # Total profit = 1000 + 100 = 1100
        self.assertEqual(position.realized_pnl, Decimal("1100"))
        # Initial balance 1000 + profit 1100 = 2100
        self.assertEqual(self.wallet.balance, Decimal("2100"))

    @patch("CoinDcx_App.services.position_service.calculate_unrealized_pnl")
    def test_no_bonus_on_loss(self, mock_pnl):
        # Set bonus to 10%
        self.profile.trade_profit_bonus_percentage = Decimal("10.00")
        self.profile.save()

        # Create a position
        position = Position.objects.create(
            user=self.user,
            symbol="BTCINR",
            side="long",
            trading_type="spot",
            entry_price=Decimal("50000"),
            quantity=Decimal("1"),
            leverage=Decimal("1"),
            margin=Decimal("50000"),
            liquidation_price=Decimal("0"),
            status="open"
        )
        
        # Mock a loss of -1000
        mock_pnl.return_value = Decimal("-1000")

        # Close position
        close_position(position.id, self.user)

        # Reload wallet and position
        self.wallet.refresh_from_db()
        position.refresh_from_db()

        # Profit should be exactly -1000 (no bonus)
        self.assertEqual(position.realized_pnl, Decimal("-1000"))
        # Initial balance 1000 - 1000 = 0
        self.assertEqual(self.wallet.balance, Decimal("0"))

class LossDistributionTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="testuser2", password="password")
        self.profile, _ = Profile.objects.get_or_create(user=self.user)
        self.wallet = Wallet.objects.create(user=self.user, balance=Decimal("1000"), available_balance=Decimal("900"), locked_balance=Decimal("100"))
        
        self.position = Position.objects.create(
            user=self.user,
            symbol="BTCUSDT",
            side="long",
            trading_type="margin",
            entry_price=Decimal("50000"),
            quantity=Decimal("0.1"),
            leverage=Decimal("10"),
            margin=Decimal("100"),
            liquidation_price=Decimal("45000"),
            status="open"
        )

    @patch("CoinDcx_App.services.position_service.calculate_unrealized_pnl")
    def test_loss_distribution_global(self, mock_pnl):
        from .models import SystemSetting
        # Mock a loss of -100
        mock_pnl.return_value = Decimal("-100")
        
        # Set global loss distribution ratio to 20%
        SystemSetting.objects.create(key="LOSS_DISTRIBUTION_RATIO", value="20")
        
        # Close position
        close_position(self.position.id, self.user)
        
        # Reload wallet and position
        self.wallet.refresh_from_db()
        self.position.refresh_from_db()
        
        # Expected:
        # Loss = 100
        # Refund = 100 * 20% = 20
        # Final PnL = -100 + 20 = -80
        # New balance = 1000 - 80 = 920
        self.assertEqual(self.position.realized_pnl, Decimal("-80"))
        self.assertEqual(self.wallet.balance, Decimal("920"))

    @patch("CoinDcx_App.services.position_service.calculate_unrealized_pnl")
    def test_loss_distribution_profile_override(self, mock_pnl):
        from .models import SystemSetting
        # Mock a loss of -100
        mock_pnl.return_value = Decimal("-100")
        
        # Set global ratio to 20%, but profile ratio to 50%
        SystemSetting.objects.create(key="LOSS_DISTRIBUTION_RATIO", value="20")
        self.profile.loss_distribution_ratio = Decimal("50")
        self.profile.save()
        
        # Close position
        close_position(self.position.id, self.user)
        
        # Reload wallet and position
        self.wallet.refresh_from_db()
        self.position.refresh_from_db()
        
        # Expected:
        # Loss = 100
        # Refund = 100 * 50% = 50
        # Final PnL = -100 + 50 = -50
        self.assertEqual(self.position.realized_pnl, Decimal("-50"))
        self.assertEqual(self.wallet.balance, Decimal("950"))
