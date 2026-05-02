(function () {
    var configEl = document.getElementById("crm-dashboard-config");
    var config = configEl ? JSON.parse(configEl.textContent) : {};
    var userId = config.userId || "";
    var crmSlug = config.crmSlug || "public";
    var inrRate = parseFloat(config.inrRate) || 83;

    function apiHeaders() {
        return { "X-User-Id": userId, "X-CRM-Slug": crmSlug };
    }

    function fmtMoney(value) {
        return "$" + parseFloat(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }

    function fmtINR(usdVal) {
        var inrVal = parseFloat(usdVal || 0) * inrRate;
        return "₹" + inrVal.toLocaleString("en-IN", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
    }

    async function loadDashboard() {
        try {
            var walletRes = await fetch("/api/wallet", { headers: apiHeaders() });
            var wallet = await walletRes.json();
            if (wallet.status === "ok") {
                document.getElementById("stat-balance").innerHTML = fmtMoney(wallet.balance) + ' <small style="display:block;font-size:.65rem;color:var(--text3);font-weight:400">' + fmtINR(wallet.balance) + '</small>';
                document.getElementById("stat-available").innerHTML = fmtMoney(wallet.available_balance) + ' <small style="display:block;font-size:.65rem;color:var(--text3);font-weight:400">' + fmtINR(wallet.available_balance) + '</small>';
                document.getElementById("stat-locked").innerHTML = fmtMoney(wallet.locked_balance) + ' <small style="display:block;font-size:.65rem;color:var(--text3);font-weight:400">' + fmtINR(wallet.locked_balance) + '</small>';
                document.getElementById("wallet-detail").innerHTML = [
                    { label: "Total Balance", val: fmtMoney(wallet.balance), sub: fmtINR(wallet.balance), cls: "" },
                    { label: "Available", val: fmtMoney(wallet.available_balance), sub: fmtINR(wallet.available_balance), cls: "up" },
                    { label: "Locked Margin", val: fmtMoney(wallet.locked_balance), sub: fmtINR(wallet.locked_balance), cls: "" }
                ].map(function (row) {
                    return '<div style="display:flex;justify-content:space-between;align-items:center;padding:9px 0;border-bottom:1px solid var(--border)">' +
                        '<span style="color:var(--text2);font-size:.78rem">' + row.label + '</span>' +
                        '<div style="text-align:right">' +
                            '<div style="font-family:var(--mono);font-weight:600;font-size:.85rem" class="' + row.cls + '">' + row.val + '</div>' +
                            '<div style="font-size:.65rem;color:var(--text3)">' + row.sub + '</div>' +
                        '</div>' +
                    '</div>';
                }).join("") + '<a href="/crm/crypto-deposit/" class="btn btn-success" style="width:100%;justify-content:center;margin-top:10px">Add Funds</a>';
            }
        } catch (err) {}

        try {
            var positionsRes = await fetch("/api/position", { headers: apiHeaders() });
            var payload = await positionsRes.json();
            var positions = payload.positions || [];
            var tbody = document.getElementById("positions-body");
            document.getElementById("stat-positions").textContent = positions.length;
            var types = Array.from(new Set(positions.map(function (position) { return position.trading_type; })));
            document.getElementById("stat-pos-types").textContent = types.length ? types.join(" / ") : "None active";

            if (!positions.length) {
                tbody.innerHTML = '<tr><td colspan="10" style="padding:0"><div class="empty-state"><div><strong>No active exposure</strong><span>There are no open positions right now. <a href="/crm/position-open/" style="color:var(--accent);text-decoration:none">Create a client order</a></span></div></div></td></tr>';
                return;
            }

            var sideMap = { buy: ["badge-green", "BUY"], sell: ["badge-red", "SELL"] };
            var typeMap = { spot: "badge-blue", margin: "badge-yellow", futures: "badge-blue" };
            tbody.innerHTML = positions.map(function (position) {
                var side = sideMap[position.side] || ["badge-gray", position.side];
                var typeClass = typeMap[position.trading_type] || "badge-gray";
                return '<tr>' +
                    '<td class="mono" style="color:var(--text3)">#' + position.id + '</td>' +
                    '<td><span style="font-weight:700">' + position.symbol.toUpperCase() + '</span></td>' +
                    '<td><span class="badge ' + typeClass + '">' + position.trading_type + '</span></td>' +
                    '<td><span class="badge ' + side[0] + '">' + side[1] + '</span></td>' +
                    '<td class="mono">$' + parseFloat(position.entry_price).toLocaleString("en-US", { minimumFractionDigits: 2 }) + '</td>' +
                    '<td class="mono">' + parseFloat(position.quantity).toFixed(6) + '</td>' +
                    '<td class="mono">' + position.leverage + 'x</td>' +
                    '<td class="mono" style="color:var(--red)">' + (parseFloat(position.liquidation_price) > 0 ? "$" + parseFloat(position.liquidation_price).toFixed(2) : "—") + '</td>' +
                    '<td><span class="badge badge-green">Open</span></td>' +
                    '<td><button class="btn btn-danger btn-sm" onclick="closePos(' + position.id + ')">Close</button></td>' +
                    '</tr>';
            }).join("");
        } catch (err) {
            document.getElementById("positions-body").innerHTML = '<tr><td colspan="10" style="padding:0"><div class="empty-state"><div><strong style="color:var(--red)">Unable to load exposure</strong><span>Position data could not be retrieved for this client.</span></div></div></td></tr>';
        }
    }

    window.closePos = async function (id) {
        if (!confirm("Close position #" + id + "?")) {
            return;
        }
        var response = await fetch("/api/position/close", {
            method: "POST",
            headers: Object.assign({}, apiHeaders(), { "Content-Type": "application/json" }),
            body: JSON.stringify({ position_id: id })
        });
        var payload = await response.json();
        if (payload.status === "ok") {
            loadDashboard();
        } else {
            alert("Error: " + (payload.message || "Unknown"));
        }
    };

    window.copyReferral = function (code) {
        navigator.clipboard.writeText(code);
        alert("Referral code copied: " + code);
    };

    loadDashboard();
    setInterval(loadDashboard, 10000);
})();
