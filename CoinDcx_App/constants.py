from decimal import Decimal

# Financial Precision
DEFAULT_MAX_DIGITS = 20
DEFAULT_DECIMAL_PLACES = 8
MIN_TRADE_AMOUNT = Decimal("0.00000001")

# Order & Position Sides
SIDE_LONG = "long"
SIDE_SHORT = "short"

SIDE_CHOICES = (
    (SIDE_LONG, "Long"),
    (SIDE_SHORT, "Short"),
)

SIDE_ALIASES = {
    "buy": SIDE_LONG,
    "long": SIDE_LONG,
    "sell": SIDE_SHORT,
    "short": SIDE_SHORT,
}

# Order Types
ORDER_TYPE_MARKET = "market"
ORDER_TYPE_LIMIT = "limit"
ORDER_TYPE_STOP_MARKET = "stop_market"
ORDER_TYPE_STOP_LIMIT = "stop_limit"

ORDER_TYPE_CHOICES = (
    (ORDER_TYPE_MARKET, "Market"),
    (ORDER_TYPE_LIMIT, "Limit"),
    (ORDER_TYPE_STOP_MARKET, "Stop Market"),
    (ORDER_TYPE_STOP_LIMIT, "Stop Limit"),
)

ORDER_TYPE_ALIASES = {
    "market": ORDER_TYPE_MARKET,
    "market_order": ORDER_TYPE_MARKET,
    "limit": ORDER_TYPE_LIMIT,
    "limit_order": ORDER_TYPE_LIMIT,
    "stop_market": ORDER_TYPE_STOP_MARKET,
    "stop_limit": ORDER_TYPE_STOP_LIMIT,
}

# Trading Types
TRADING_TYPE_SPOT = "spot"
TRADING_TYPE_MARGIN = "margin"
TRADING_TYPE_FUTURES = "futures"

TRADING_TYPE_CHOICES = (
    (TRADING_TYPE_SPOT, "Spot"),
    (TRADING_TYPE_MARGIN, "Margin"),
    (TRADING_TYPE_FUTURES, "Futures"),
)

# Order Statuses
STATUS_OPEN = "open"
STATUS_UNTRIGGERED = "untriggered"
STATUS_FILLED = "filled"
STATUS_CANCELLED = "cancelled"
STATUS_LIQUIDATED = "liquidated"
STATUS_CLOSED = "closed"

ORDER_STATUS_CHOICES = (
    (STATUS_OPEN, "Open"),
    (STATUS_UNTRIGGERED, "Untriggered"),
    (STATUS_FILLED, "Filled"),
    (STATUS_CANCELLED, "Cancelled"),
)

POSITION_STATUS_CHOICES = (
    (STATUS_OPEN, "Open"),
    (STATUS_CLOSED, "Closed"),
    (STATUS_LIQUIDATED, "Liquidated"),
)

# Crypto Precision (often higher than USD precision)
CRYPTO_MAX_DIGITS = 30
CRYPTO_DECIMAL_PLACES = 18

# Crypto Deposit Statuses
DEPOSIT_STATUS_WAITING = "waiting"
DEPOSIT_STATUS_CONFIRMING = "confirming"
DEPOSIT_STATUS_CONFIRMED = "confirmed"
DEPOSIT_STATUS_SENDING = "sending"
DEPOSIT_STATUS_PARTIAL = "partially_paid"
DEPOSIT_STATUS_FINISHED = "finished"
DEPOSIT_STATUS_FAILED = "failed"
DEPOSIT_STATUS_REFUNDED = "refunded"
DEPOSIT_STATUS_EXPIRED = "expired"

DEPOSIT_STATUS_CHOICES = [
    (DEPOSIT_STATUS_WAITING, "Waiting"),
    (DEPOSIT_STATUS_CONFIRMING, "Confirming"),
    (DEPOSIT_STATUS_CONFIRMED, "Confirmed"),
    (DEPOSIT_STATUS_SENDING, "Sending"),
    (DEPOSIT_STATUS_PARTIAL, "Partial"),
    (DEPOSIT_STATUS_FINISHED, "Finished"),
    (DEPOSIT_STATUS_FAILED, "Failed"),
    (DEPOSIT_STATUS_REFUNDED, "Refunded"),
    (DEPOSIT_STATUS_EXPIRED, "Expired"),
]

# Crypto Withdrawal Statuses
WITHDRAWAL_STATUS_PENDING = "pending"
WITHDRAWAL_STATUS_APPROVED = "approved"
WITHDRAWAL_STATUS_REJECTED = "rejected"
WITHDRAWAL_STATUS_SENT = "sent"
WITHDRAWAL_STATUS_FAILED = "failed"

WITHDRAWAL_STATUS_CHOICES = [
    (WITHDRAWAL_STATUS_PENDING, "Pending"),
    (WITHDRAWAL_STATUS_APPROVED, "Approved"),
    (WITHDRAWAL_STATUS_REJECTED, "Rejected"),
    (WITHDRAWAL_STATUS_SENT, "Sent"),
    (WITHDRAWAL_STATUS_FAILED, "Failed"),
]

# Transaction Types
TRANSACTION_DEPOSIT = "deposit"
TRANSACTION_WITHDRAWAL = "withdrawal"
TRANSACTION_TRADE_PNL = "trade_pnl"
TRANSACTION_MARGIN_LOCK = "trade_margin_lock"
TRANSACTION_MARGIN_RELEASE = "trade_margin_release"
TRANSACTION_BONUS = "bonus"
TRANSACTION_REFUND = "refund"
TRANSACTION_ADMIN_ADJUST = "admin_adjustment"

TRANSACTION_TYPE_CHOICES = (
    (TRANSACTION_DEPOSIT, "Deposit"),
    (TRANSACTION_WITHDRAWAL, "Withdrawal"),
    (TRANSACTION_TRADE_PNL, "Trade PnL"),
    (TRANSACTION_MARGIN_LOCK, "Trade Margin Lock"),
    (TRANSACTION_MARGIN_RELEASE, "Trade Margin Release"),
    (TRANSACTION_BONUS, "Bonus"),
    (TRANSACTION_REFUND, "Loss Refund"),
    (TRANSACTION_ADMIN_ADJUST, "Admin Adjustment"),
)
