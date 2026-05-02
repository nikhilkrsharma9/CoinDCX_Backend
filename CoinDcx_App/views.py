from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from django.views.decorators.cache import never_cache
from django.contrib import messages
from functools import wraps

def admin_or_impersonated_required(login_url="crm_admin_login"):
    """
    Decorator for views that checks if the user is staff OR is an admin impersonating a user.
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if request.user.is_authenticated:
                if request.user.is_staff or request.session.get('is_impersonated'):
                    return view_func(request, *args, **kwargs)
            
            # If not authorized, redirect to admin login
            from django.contrib.auth.views import redirect_to_login
            return redirect_to_login(request.get_full_path(), login_url)
        return _wrapped_view
    return decorator

from django.contrib.auth.models import User
from .forms import CRMUserCreationForm, CRMAuthenticationForm, SystemSettingForm
from .models import CRMClient, Wallet, Profile, SystemSetting, CryptoDeposit, CryptoWithdrawal


def price_feed_page(request):
    """Serve the price feed HTML page."""
    return render(request, "price_feed.html")


def embedded_market_feed_page(request):
    """Serve the market feed inside CRM-sized embed window."""
    return render(request, "price_feed.html", {"embedded_market": True})


@login_required
@never_cache
def crm_dashboard_page(request):
    """Serve the CRM dashboard HTML page."""
    if request.user.is_staff:
        return redirect("crm_admin_dashboard")
        
    user_id = request.user.username
    crm_slug = request.session.get("crm_slug", "public")
    
    # Get or create profile to ensure referral code exists
    profile, _ = Profile.objects.get_or_create(user=request.user)
    inr_rate = SystemSetting.get_setting("INR_PER_USD", "83")
    
    context = {
        "crm_userid": user_id,
        "crm_slug": crm_slug,
        "referral_code": profile.referral_code,
        "referral_count": request.user.referrals.count(),
        "inr_rate": inr_rate,
    }
    return render(request, "crm_dashboard.html", context)


@login_required
@never_cache
def crm_referrals_page(request):
    """Serve the dedicated Referral Program page."""
    if request.user.is_staff:
        return redirect("crm_admin_dashboard")

    profile, _ = Profile.objects.get_or_create(user=request.user)
    referrals = Profile.objects.filter(referred_by=request.user).order_by("-created_at")
    
    from decimal import Decimal
    bonus_str = SystemSetting.get_setting("REFERRAL_BONUS", "10")
    bonus_amount = Decimal(bonus_str)
    
    context = {
        "referral_code": profile.referral_code,
        "referral_count": referrals.count(),
        "total_earned": referrals.count() * bonus_amount,
        "bonus_amount": bonus_amount,
        "referrals": referrals,
        "crm_slug": request.session.get("crm_slug", "public"),
    }
    return render(request, "crm_referrals.html", context)


@login_required
@never_cache
def crm_settings_page(request):
    """Serve the user settings and profile page."""
    if request.user.is_staff:
        return redirect("crm_admin_dashboard")

    from .models import CRMClient
    import uuid
    from django.contrib.auth import update_session_auth_hash
    
    crm_slug = request.session.get("crm_slug", request.user.username)
    client = CRMClient.objects.filter(slug=crm_slug).first()
    message = None

    if request.method == "POST":
        action = request.POST.get("action")
        
        if action == "change_password":
            pw1 = request.POST.get("new_password")
            pw2 = request.POST.get("confirm_password")
            if pw1 == pw2 and len(pw1) >= 8:
                request.user.set_password(pw1)
                request.user.save()
                update_session_auth_hash(request, request.user)  # Keep user logged in
                message = "Password updated successfully."
            else:
                message = "error: Passwords do not match or are too short (min 8 chars)."
        
        elif action == "rotate_api" and client:
            new_key = f"key-{uuid.uuid4().hex[:12]}"
            client.api_key = new_key
            client.save()
            message = "Workspace API key has been rotated."

    # Calculate referral earnings
    from decimal import Decimal
    bonus_str = SystemSetting.get_setting("REFERRAL_BONUS", "10")
    bonus_amount = Decimal(bonus_str)
    referral_count = Profile.objects.filter(referred_by=request.user).count()
    
    context = {
        "crm_slug": crm_slug,
        "api_key": client.api_key if client else "No key generated",
        "referral_earnings": referral_count * bonus_amount,
        "message": message,
    }
    return render(request, "crm_settings.html", context)


@login_required
def trading_terminal_page(request):
    """Redirect legacy trade-desk traffic into the order-intake module."""
    return redirect("crm_module", module="position-open")


@login_required
def pro_trading_page(request):
    """Redirect removed pro-trading traffic into order intake."""
    return redirect("crm_module", module="position-open")


def market_watch_page(request):
    """Route market-watch traffic to the working price feed experience."""
    if request.user.is_authenticated:
        return redirect("crm_module", module="market-feed")
    return render(request, "price_feed.html")


CRM_MODULES = {
    "market-feed":    {"title": "Live Market Analytics",    "method": "GET",  "path": "/"},
    "prices":         {"title": "Live Market Analytics",    "method": "GET",  "path": "/"},
    "wallet-create":  {"title": "Onboard Client Wallet",    "method": "POST", "path": "/api/wallet/create"},
    "wallet-detail":  {"title": "View Portfolio Equities",  "method": "GET",  "path": "/api/wallet"},
    "position-open":  {"title": "Order Intake",             "method": "POST", "path": "/api/position/open"},
    "position-list":  {"title": "Exposure Book",            "method": "GET",  "path": "/api/position"},
    "position-close": {"title": "Settle & Liquidate Position", "method": "POST", "path": "/api/position/close"},
    "crypto-deposit":  {"title": "Crypto Deposit Gateway",  "method": "POST", "path": "/api/crypto/deposit/create"},
    "crypto-withdraw": {"title": "Crypto Withdrawal",       "method": "POST", "path": "/api/crypto/withdraw/create"},
}


@login_required
def crm_module_page(request, module):
    user_id = request.user.username
    cfg = CRM_MODULES.get(module)
    if not cfg:
        raise Http404("CRM module not found")
    inr_rate = SystemSetting.get_setting("INR_PER_USD", "83")
    withdrawal_fee = SystemSetting.get_setting("WITHDRAWAL_FEE_PERCENT", "0.5")
    context = {
        "module": module,
        "config": cfg,
        "crm_userid": user_id,
        "crm_slug": request.session.get("crm_slug", "public"),
        "inr_rate": inr_rate,
        "withdrawal_fee": withdrawal_fee,
    }
    return render(request, "crm_module.html", context)


@never_cache
def crm_login_page(request):
    if request.user.is_authenticated:
        if request.user.is_staff:
            return redirect("crm_admin_dashboard")
        return redirect("crm_dashboard")
    
    if request.method == "POST":
        form = CRMAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            
            # If an admin logged in here by mistake, send them to the Admin Panel
            if user.is_staff:
                return redirect("crm_admin_dashboard")
            
            # Setup session for backward compatibility
            request.session["crm_userid"] = user.username
            # Get or create a client for this user to ensure they have a workspace
            client, _ = CRMClient.objects.get_or_create(slug=user.username, defaults={"name": f"{user.username}'s CRM", "api_key": f"key-{user.username}"})
            request.session["crm_slug"] = client.slug
            
            return redirect("crm_dashboard")
    else:
        form = CRMAuthenticationForm()
    
    return render(request, "crm_login.html", {"form": form})


@never_cache
def crm_signup_page(request):
    if request.user.is_authenticated:
        return redirect("crm_dashboard")
        
    if request.method == "POST":
        form = CRMUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            referral_code = form.cleaned_data.get("referral_code")
            referred_by = None
            if referral_code:
                try:
                    referrer_profile = Profile.objects.get(referral_code=referral_code)
                    referred_by = referrer_profile.user
                except Profile.DoesNotExist:
                    pass
            
            # Create profile for the new user
            Profile.objects.create(user=user, referred_by=referred_by)

            # Create client for the new user
            client, _ = CRMClient.objects.get_or_create(slug=user.username, defaults={"name": f"{user.username}'s CRM", "api_key": f"key-{user.username}"})
            
            # Create the TENANT user and wallet that the trading engine expects
            from .services.crm_auth import get_or_create_tenant_user
            tenant_user, _ = get_or_create_tenant_user(user.username, client)
            wallet, _ = Wallet.objects.get_or_create(user=tenant_user)
            
            # Handle referral bonus
            if referred_by:
                from decimal import Decimal
                bonus_str = SystemSetting.get_setting("REFERRAL_BONUS", "10")
                try:
                    bonus_amount = Decimal(bonus_str)
                    # Credit new user wallet
                    wallet.balance += bonus_amount
                    wallet.available_balance += bonus_amount
                    wallet.save()
                    
                    # Credit referrer wallet (find their tenant wallet)
                    referrer_client = CRMClient.objects.filter(slug=referred_by.username).first()
                    if referrer_client:
                        referrer_tenant_user, _ = get_or_create_tenant_user(referred_by.username, referrer_client)
                        referrer_wallet, _ = Wallet.objects.get_or_create(user=referrer_tenant_user)
                        referrer_wallet.balance += bonus_amount
                        referrer_wallet.available_balance += bonus_amount
                        referrer_wallet.save()
                except Exception:
                    pass

            login(request, user)
            request.session["crm_userid"] = user.username
            request.session["crm_slug"] = client.slug
            
            return redirect("crm_dashboard")
    else:
        form = CRMUserCreationForm()
    
    return render(request, "crm_signup.html", {"form": form})


def crm_logout_page(request):
    logout(request)
    return redirect("crm_login")


@never_cache
def crm_admin_login_page(request):
    next_url = request.GET.get("next") or "crm_admin_dashboard"
    if request.user.is_authenticated and request.user.is_staff:
        return redirect(next_url)
    
    if request.method == "POST":
        form = CRMAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            if user.is_staff:
                login(request, user)
                return redirect(request.POST.get("next") or "crm_admin_dashboard")
            else:
                form.add_error(None, "You do not have administrative access.")
    else:
        form = CRMAuthenticationForm()
    
    return render(request, "crm_admin_login.html", {"form": form, "next": request.GET.get("next") or ""})


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_global_trade_bonus(request):
    if request.method == "POST":
        bonus_value = request.POST.get("bonus_value", "0.00")
        SystemSetting.objects.update_or_create(
            key="TRADE_PROFIT_BONUS",
            defaults={"value": bonus_value}
        )
        messages.success(request, f"Global Trade Profit Bonus updated to {bonus_value}%")
    return redirect(request.META.get('HTTP_REFERER', "crm_admin_users"))


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_global_loss_ratio(request):
    if request.method == "POST":
        ratio_value = request.POST.get("ratio_value", "0.00")
        SystemSetting.objects.update_or_create(
            key="LOSS_DISTRIBUTION_RATIO",
            defaults={"value": ratio_value}
        )
        messages.success(request, f"Global Loss Distribution Ratio updated to {ratio_value}%")
    return redirect(request.META.get('HTTP_REFERER', "crm_admin_settings"))


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_global_inr_rate(request):
    if request.method == "POST":
        inr_value = request.POST.get("inr_value", "83")
        SystemSetting.objects.update_or_create(
            key="INR_PER_USD",
            defaults={"value": inr_value}
        )
        messages.success(request, f"Global INR Exchange Rate updated to ₹{inr_value}")
    return redirect(request.META.get('HTTP_REFERER', "crm_admin_settings"))


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_featured_currencies(request):
    if request.method == "POST":
        import json
        currencies_raw = request.POST.get("currencies_json")
        try:
            # Validate JSON
            currencies = json.loads(currencies_raw)
            SystemSetting.objects.update_or_create(
                key="FEATURED_CURRENCIES",
                defaults={"value": json.dumps(currencies)}
            )
            messages.success(request, "Featured Cryptocurrencies updated successfully.")
        except Exception as e:
            messages.error(request, f"Invalid JSON format: {str(e)}")
    return redirect(request.META.get('HTTP_REFERER', "crm_admin_settings"))


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_referral_bonus(request):
    if request.method == "POST":
        bonus_value = request.POST.get("bonus_value", "10")
        SystemSetting.objects.update_or_create(
            key="REFERRAL_BONUS",
            defaults={"value": bonus_value}
        )
        messages.success(request, f"Referral Bonus updated to ${bonus_value}")
    return redirect(request.META.get('HTTP_REFERER', "crm_admin_referrals"))


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_fees_page(request):
    """Serve the fee configuration page."""
    withdrawal_fee_percent = SystemSetting.get_setting("WITHDRAWAL_FEE_PERCENT", "0.5")
    withdrawal_fixed_fee = SystemSetting.get_setting("WITHDRAWAL_FIXED_FEE", "0.00")
    trade_fee_percent = SystemSetting.get_setting("TRADE_FEE_PERCENT", "0.00")
    
    context = {
        "withdrawal_fee_percent": withdrawal_fee_percent,
        "withdrawal_fixed_fee": withdrawal_fixed_fee,
        "trade_fee_percent": trade_fee_percent,
    }
    return render(request, "crm_admin_fees.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_system_fees(request):
    """Update global system fees (supports partial updates)."""
    if request.method == "POST":
        withdrawal_fee = request.POST.get("withdrawal_fee_percent")
        withdrawal_fixed = request.POST.get("withdrawal_fixed_fee")
        trade_fee = request.POST.get("trade_fee_percent")
        
        if withdrawal_fee is not None:
            SystemSetting.objects.update_or_create(key="WITHDRAWAL_FEE_PERCENT", defaults={"value": withdrawal_fee})
        if withdrawal_fixed is not None:
            SystemSetting.objects.update_or_create(key="WITHDRAWAL_FIXED_FEE", defaults={"value": withdrawal_fixed})
        if trade_fee is not None:
            SystemSetting.objects.update_or_create(key="TRADE_FEE_PERCENT", defaults={"value": trade_fee})
        
        messages.success(request, "System fees updated successfully.")
    return redirect("crm_admin_fees")


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_impersonate_user(request, user_id):
    """Log in as a specific user (impersonation)."""
    try:
        user_to_impersonate = User.objects.get(pk=user_id)
        if user_to_impersonate.is_staff:
            messages.error(request, "Cannot impersonate other staff members.")
            return redirect("crm_admin_users")
        
        # Save original admin ID in session before switching
        original_admin_id = request.user.id
        
        # Log out current admin but keep session for a moment? 
        # Actually, login() will flush the session. We need to store the admin ID after login.
        from django.contrib.auth import login
        
        # We need to specify the backend if multiple are used, but usually it's fine.
        # To avoid password check, we manually set the backend.
        user_to_impersonate.backend = 'django.contrib.auth.backends.ModelBackend'
        login(request, user_to_impersonate)
        
        # Mark session as impersonated and store original admin
        request.session['is_impersonated'] = True
        request.session['original_admin_id'] = original_admin_id
        
        # Setup crm_userid and crm_slug for the user
        request.session["crm_userid"] = user_to_impersonate.username
        client = CRMClient.objects.filter(slug=user_to_impersonate.username).first()
        if client:
            request.session["crm_slug"] = client.slug
            
        messages.success(request, f"Now impersonating {user_to_impersonate.username}")
        return redirect("crm_dashboard")
        
    except User.DoesNotExist:
        messages.error(request, "User not found.")
        return redirect("crm_admin_users")


def crm_admin_stop_impersonate(request):
    """Stop impersonating and return to admin account."""
    if not request.session.get('is_impersonated'):
        return redirect("crm_dashboard")
        
    original_admin_id = request.session.get('original_admin_id')
    try:
        admin_user = User.objects.get(pk=original_admin_id)
        if not admin_user.is_staff:
            logout(request)
            return redirect("crm_login")
            
        from django.contrib.auth import login
        admin_user.backend = 'django.contrib.auth.backends.ModelBackend'
        login(request, admin_user)
        
        messages.success(request, "Returned to admin session.")
        return redirect("crm_admin_users")
    except User.DoesNotExist:
        logout(request)
        return redirect("crm_login")


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_settings_page(request):
    from decimal import Decimal
    from .api.crypto_gateway_api import get_featured_currencies
    import json
    
    inr_rate = SystemSetting.get_setting("INR_PER_USD", "83")
    featured_currencies = get_featured_currencies()
    currencies_json = json.dumps(featured_currencies, indent=4)
    
    context = {
        "inr_rate": inr_rate,
        "featured_currencies": featured_currencies,
        "currencies_json": currencies_json,
    }
    return render(request, "crm_admin_settings.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_dashboard_page(request):
    from decimal import Decimal
    ref_bonus = SystemSetting.get_setting("REFERRAL_BONUS", "10")
    trade_bonus = SystemSetting.get_setting("TRADE_PROFIT_BONUS", "0.00")
    loss_ratio_val = SystemSetting.get_setting("LOSS_DISTRIBUTION_RATIO", "0.00")
    loss_ratio = Decimal(loss_ratio_val)
    lost_ratio = Decimal("100.00") - loss_ratio

    context = {
        "total_users": Profile.objects.count(),
        "total_referrals": Profile.objects.exclude(referred_by=None).count(),
        "total_deposits": CryptoDeposit.objects.filter(status="finished").count(),
        "ref_bonus": ref_bonus,
        "trade_bonus": trade_bonus,
        "loss_ratio": loss_ratio,
        "lost_ratio": lost_ratio,
    }
    return render(request, "crm_admin_dashboard.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_users_page(request):
    """List all platform users and their basic details."""
    from decimal import Decimal
    users = User.objects.all().order_by("-date_joined")
    profiles = Profile.objects.select_related('user', 'referred_by').order_by("-user__date_joined", "-user__id")
    trade_bonus = SystemSetting.get_setting("TRADE_PROFIT_BONUS", "0.00")
    global_pip_spread = SystemSetting.get_setting("PIP_SPREAD", "0.00")
    global_loss_ratio_val = SystemSetting.get_setting("LOSS_DISTRIBUTION_RATIO", "0.00")
    global_loss_ratio = Decimal(global_loss_ratio_val)
    global_lost_ratio = Decimal("100.00") - global_loss_ratio

    # Pre-calculate lost ratios for profiles
    for p in profiles:
        p.lost_ratio = Decimal("100.00") - p.loss_distribution_ratio
    
    context = {
        "users": users,
        "profiles": profiles,
        "trade_bonus": trade_bonus,
        "global_pip_spread": global_pip_spread,
        "global_loss_ratio": global_loss_ratio,
        "global_lost_ratio": global_lost_ratio,
    }
    return render(request, "crm_admin_users.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_global_pip_spread(request):
    if request.method == "POST":
        pip_spread = request.POST.get("pip_spread", "0.00")
        SystemSetting.objects.update_or_create(
            key="PIP_SPREAD",
            defaults={"value": pip_spread}
        )
        messages.success(request, f"Global Pip Spread updated to {pip_spread}%")
    return redirect("crm_admin_users")


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_user_pip_spread(request, profile_id):
    if request.method == "POST":
        try:
            profile = Profile.objects.get(id=profile_id)
            pip_spread = request.POST.get("pip_spread")
            profile.pip_spread = pip_spread
            profile.save()
            messages.success(request, f"Pip Spread for {profile.user.username} updated to {pip_spread}%")
        except Profile.DoesNotExist:
            messages.error(request, "User profile not found")
    return redirect("crm_admin_users")

@admin_or_impersonated_required(login_url="crm_admin_login")
def update_user_bonus(request, profile_id):
    if request.method == "POST":
        try:
            profile = Profile.objects.get(id=profile_id)
            bonus = request.POST.get("bonus")
            profile.trade_profit_bonus_percentage = bonus
            profile.save()
            messages.success(request, f"Trade Bonus for {profile.user.username} updated to {bonus}%")
        except Profile.DoesNotExist:
            messages.error(request, "User profile not found")
    return redirect("crm_admin_users")


@admin_or_impersonated_required(login_url="crm_admin_login")
def update_user_loss_ratio(request, profile_id):
    if request.method == "POST":
        try:
            profile = Profile.objects.get(id=profile_id)
            ratio = request.POST.get("ratio")
            profile.loss_distribution_ratio = ratio
            profile.save()
            messages.success(request, f"Loss Ratio for {profile.user.username} updated to {ratio}%")
        except Profile.DoesNotExist:
            messages.error(request, "User profile not found")
    return redirect("crm_admin_users")


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_referrals_page(request):
    """Dedicated log of all referral relationships."""
    referrals = Profile.objects.exclude(referred_by=None).select_related('user', 'referred_by').order_by("-created_at")
    ref_bonus = SystemSetting.get_setting("REFERRAL_BONUS", "10")
    
    context = {
        "referrals": referrals,
        "ref_bonus": ref_bonus,
    }
    return render(request, "crm_admin_referrals.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_finance_page(request):
    """Overview of all financial transactions."""
    from decimal import Decimal
    from .models import CryptoDeposit, CryptoWithdrawal, Transaction
    deposit_qs = CryptoDeposit.objects.all().order_by("-created_at")
    withdrawal_qs = CryptoWithdrawal.objects.all().order_by("-created_at")
    transaction_qs = Transaction.objects.select_related("user").all().order_by("-created_at")
    deposits = deposit_qs[:50]
    withdrawals = withdrawal_qs[:50]
    transactions = transaction_qs[:100]
    finished_deposits = deposit_qs.filter(status="finished")
    pending_withdrawals = withdrawal_qs.filter(status="pending")
    
    context = {
        "deposits": deposits,
        "withdrawals": withdrawals,
        "transactions": transactions,
        "deposit_total": sum((item.price_amount for item in finished_deposits), Decimal("0")),
        "withdrawal_total": sum((item.amount_usd for item in withdrawal_qs), Decimal("0")),
        "pending_withdrawals_count": pending_withdrawals.count(),
        "ledger_count": transaction_qs.count(),
    }
    return render(request, "crm_admin_finance.html", context)


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_setting_delete_page(request, pk):
    try:
        setting = SystemSetting.objects.get(pk=pk)
        setting.delete()
    except SystemSetting.DoesNotExist:
        pass
    return redirect("crm_admin_dashboard")


@admin_or_impersonated_required(login_url="crm_admin_login")
def crm_admin_revenue_page(request):
    """Detailed breakdown of platform revenue from spreads and fees."""
    from decimal import Decimal
    from django.db.models import Sum, F, ExpressionWrapper, DecimalField
    from .models import CryptoWithdrawal, Order, Position

    # 1. Withdrawal Fees
    withdrawal_fees = CryptoWithdrawal.objects.filter(status="sent").aggregate(total=Sum("fee_usd"))["total"] or Decimal("0")

    # 2. Trading Commission Fees (from all filled orders)
    trading_fees = Order.objects.filter(status="filled").aggregate(total=Sum("fee"))["total"] or Decimal("0")

    # 3. Pip Spread Revenue
    # We calculate it from both active positions and filled orders (to cover past history)
    # Revenue = abs(execution_price - market_price) * quantity
    # For simplicity, we use the saved 'fee' and 'market_price'
    
    positions = Position.objects.all()
    spread_revenue = Decimal("0")
    for pos in positions:
        if pos.market_price:
            diff = abs(pos.entry_price - pos.market_price)
            spread_revenue += (diff * pos.quantity)

    # Also add spread from closed orders that didn't become positions (if any)
    # Actually, in our system every filled order becomes a position. 
    # But for safety, we could check historical orders too.

    total_revenue = withdrawal_fees + trading_fees + spread_revenue

    context = {
        "withdrawal_fees": withdrawal_fees,
        "trading_fees": trading_fees,
        "spread_revenue": spread_revenue,
        "total_revenue": total_revenue,
        "recent_positions": positions.order_by("-opened_at")[:20],
        "recent_withdrawals": CryptoWithdrawal.objects.filter(status="sent").order_by("-updated_at")[:20],
    }
    return render(request, "crm_admin_revenue.html", context)
