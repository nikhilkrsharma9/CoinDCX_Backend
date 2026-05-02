(function () {
"use strict";

var API_CANDIDATES = ["/api/prices", "/api/prices/"];
var POLL = 1000;
var HIST = 40;
var ROW_H = 44;
var OVERSCAN = 20;

var prev = {};
var hist = {};
var hl = {};
var allPrices = {};
var sortK = "pair";
var sortA = true;
var filter = "all";
var sel = null;
var currentSymbols = [];
var scrollRaf = false;

function $(id) { return document.getElementById(id); }
var tb = $("tb");
var empt = $("empt");
var det = $("detail");
var tw = $("tw");

function hue(symbol) { var h = 0; for (var i = 0; i < symbol.length; i++) { h = symbol.charCodeAt(i) + ((h << 5) - h); } return ((h % 360) + 360) % 360; }
function col(symbol) { return "hsl(" + hue(symbol) + ",55%,48%)"; }
function base(symbol) { return symbol.length >= 6 ? symbol.slice(0, -3).toUpperCase() : symbol.toUpperCase(); }
function qt(symbol) { return symbol.length >= 6 ? symbol.slice(-3).toUpperCase() : ""; }
function rowPrice(value) { if (value == null) { return null; } if (typeof value === "number") { return value; } if (typeof value === "object" && value.price != null) { return Number(value.price); } return null; }
function rowBid(value) { return value && typeof value === "object" && value.bid_price != null ? Number(value.bid_price) : null; }
function rowAsk(value) { return value && typeof value === "object" && value.ask_price != null ? Number(value.ask_price) : null; }
function rowTs(value) { return value && typeof value === "object" && value.timestamp ? value.timestamp : null; }
function fP(price) { if (price == null) { return "—"; } if (price >= 1000) { return "$" + price.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }); } if (price >= 1) { return "$" + price.toFixed(4); } if (price >= 0.01) { return "$" + price.toFixed(6); } return "$" + price.toFixed(8); }
function chg(symbol, price) { var old = prev[symbol]; return (old != null && old !== 0) ? ((price - old) / old * 100) : null; }

function filtered(prices) {
    var query = $("q").value.toLowerCase().trim();
    var syms = Object.keys(prices);
    if (filter !== "all") { syms = syms.filter(function (symbol) { return symbol.endsWith(filter); }); }
    if (query) { syms = syms.filter(function (symbol) { return symbol.includes(query); }); }
    syms.sort(function (a, b) {
        var va;
        var vb;
        switch (sortK) {
            case "price": va = rowPrice(prices[a]) || 0; vb = rowPrice(prices[b]) || 0; break;
            case "chg": va = chg(a, rowPrice(prices[a])) || 0; vb = chg(b, rowPrice(prices[b])) || 0; break;
            case "high": va = hl[a] && hl[a].h || 0; vb = hl[b] && hl[b].h || 0; break;
            case "low": va = hl[a] && hl[a].l || Infinity; vb = hl[b] && hl[b].l || Infinity; break;
            default: return sortA ? a.localeCompare(b) : b.localeCompare(a);
        }
        return sortA ? va - vb : vb - va;
    });
    return syms;
}

function render(prices) {
    var syms = filtered(prices);
    currentSymbols = syms;
    $("cnt").textContent = String(syms.length);
    if (!syms.length) {
        tb.innerHTML = "";
        empt.style.display = "flex";
        empt.querySelector("h3").textContent = Object.keys(prices).length ? "No results" : "No data yet";
        return;
    }
    empt.style.display = "none";
    renderVisibleRows();
}

function renderVisibleRows() {
    var total = currentSymbols.length;
    if (!total) {
        tb.innerHTML = "";
        return;
    }
    var viewH = Math.max(tw.clientHeight, ROW_H);
    var start = Math.max(0, Math.floor(tw.scrollTop / ROW_H) - OVERSCAN);
    var end = Math.min(total, start + Math.ceil(viewH / ROW_H) + (OVERSCAN * 2));
    var topPad = start * ROW_H;
    var bottomPad = Math.max(0, (total - end) * ROW_H);
    var html = '<tr aria-hidden="true"><td colspan="6" style="height:' + topPad + 'px;padding:0;border:0"></td></tr>';

    for (var i = start; i < end; i++) {
        var symbol = currentSymbols[i];
        var row = allPrices[symbol];
        var price = rowPrice(row);
        var change = chg(symbol, price);
        var high = hl[symbol] && hl[symbol].h;
        var low = hl[symbol] && hl[symbol].l;
        var changeClass = change == null ? "" : change >= 0 ? "up" : "dn";
        var priceColor = change == null ? "var(--text)" : change >= 0 ? "var(--green)" : "var(--red)";
        var flash = prev[symbol] != null && prev[symbol] !== price ? (price > prev[symbol] ? "fg" : "fr") : "";
        var selected = sel === symbol ? "selected" : "";
        html += '<tr class="' + flash + ' ' + selected + '" data-s="' + symbol + '">' +
            '<td class="t-n">' + (i + 1) + '</td>' +
            '<td><div class="t-pair"><div class="t-icon" style="background:' + col(symbol) + '">' + base(symbol).slice(0, 3) + '</div><div><span class="t-sym">' + base(symbol) + '</span><span class="t-qt"> / ' + qt(symbol) + '</span></div></div></td>' +
            '<td class="t-pr" style="color:' + priceColor + '">' + fP(price) + '</td>' +
            '<td class="t-ch ' + changeClass + '">' + (change != null ? (change >= 0 ? "+" : "") + change.toFixed(3) + "%" : "—") + '</td>' +
            '<td class="t-hl">' + (high != null ? fP(high) : "—") + '</td>' +
            '<td class="t-hl">' + (low != null ? fP(low) : "—") + '</td>' +
            "</tr>";
    }
    html += '<tr aria-hidden="true"><td colspan="6" style="height:' + bottomPad + 'px;padding:0;border:0"></td></tr>';
    tb.innerHTML = html;
}

function showDetail(symbol) {
    sel = symbol;
    det.classList.add("open");
    updateDetail();
}

function closeDetail() {
    sel = null;
    det.classList.remove("open");
    render(allPrices);
}

function updateDetail() {
    if (!sel) { return; }
    var row = allPrices[sel];
    var price = rowPrice(row);
    var change = chg(sel, price);
    var high = hl[sel] && hl[sel].h;
    var low = hl[sel] && hl[sel].l;
    var data = hist[sel] || [];
    var bid = rowBid(row);
    var ask = rowAsk(row);
    var ts = rowTs(row);
    $("d-title").innerHTML = '<div class="t-icon" style="background:' + col(sel) + ';width:28px;height:28px;font-size:.65rem">' + base(sel).slice(0, 3) + "</div> " + base(sel) + " / " + qt(sel);
    var changeClass = change == null ? "" : change >= 0 ? "up" : "dn";
    var priceColor = change == null ? "" : change >= 0 ? "var(--green)" : "var(--red)";
    var chart = "";

    if (data.length >= 2) {
        var width = 320;
        var height = 110;
        var pad = 4;
        var min = Math.min.apply(null, data);
        var max = Math.max.apply(null, data);
        var range = max - min || 1;
        var step = (width - pad * 2) / (data.length - 1);
        var lineColor = change != null && change < 0 ? "#dc2626" : "#059669";
        var d = "";
        var area = "";
        data.forEach(function (value, index) {
            var x = pad + index * step;
            var y = height - pad - ((value - min) / range) * (height - pad * 2);
            d += (index ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1) + " ";
            area += (index ? "L" : "M") + x.toFixed(1) + "," + y.toFixed(1) + " ";
        });
        area += "L" + (pad + (data.length - 1) * step).toFixed(1) + "," + height + " L" + pad + "," + height + " Z";
        var gid = "g" + Math.random().toString(36).slice(2, 6);
        chart = '<svg viewBox="0 0 ' + width + " " + height + '" preserveAspectRatio="none"><defs><linearGradient id="' + gid + '" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="' + lineColor + '" stop-opacity=".15"/><stop offset="100%" stop-color="' + lineColor + '" stop-opacity="0"/></linearGradient></defs><path d="' + area + '" fill="url(#' + gid + ')"/><path d="' + d + '" fill="none" stroke="' + lineColor + '" stroke-width="2"/></svg>';
    }

    $("d-body").innerHTML = '<div class="d-price-big" style="color:' + (priceColor || "var(--text)") + '">' + fP(price) + '</div>' +
        '<div class="d-chg ' + changeClass + '">' + (change != null ? (change >= 0 ? "▲ +" : "▼ ") + change.toFixed(4) + "%" : "—") + '</div>' +
        '<div class="d-chart">' + (chart || '<div style="display:grid;place-items:center;height:100%;color:var(--text3);font-size:.8rem">Collecting data…</div>') + "</div>" +
        '<table class="d-table">' +
        "<tr><td>Pair</td><td>" + base(sel) + " / " + qt(sel) + "</td></tr>" +
        "<tr><td>Price</td><td>" + fP(price) + "</td></tr>" +
        "<tr><td>Bid</td><td>" + (bid != null ? fP(bid) : "—") + "</td></tr>" +
        "<tr><td>Ask</td><td>" + (ask != null ? fP(ask) : "—") + "</td></tr>" +
        "<tr><td>Session High</td><td>" + (high != null ? fP(high) : "—") + "</td></tr>" +
        "<tr><td>Session Low</td><td>" + (low != null ? fP(low) : "—") + "</td></tr>" +
        "<tr><td>Spread (H-L)</td><td>" + (high != null && low != null ? fP(high - low) : "—") + "</td></tr>" +
        "<tr><td>Data Points</td><td>" + data.length + " / " + HIST + "</td></tr>" +
        "</table>" +
        '<div class="d-ticks">Last updated ' + (ts ? new Date(ts).toLocaleTimeString() : new Date().toLocaleTimeString()) + "</div>";
}

tb.addEventListener("click", function (event) {
    var tr = event.target.closest("tr");
    if (!tr) { return; }
    showDetail(tr.dataset.s);
    render(allPrices);
});
$("d-close").addEventListener("click", closeDetail);
tw.addEventListener("scroll", function () {
    if (scrollRaf) { return; }
    scrollRaf = true;
    requestAnimationFrame(function () {
        scrollRaf = false;
        renderVisibleRows();
    });
});

async function fetchPrices() {
    for (var i = 0; i < API_CANDIDATES.length; i++) {
        try {
            var response = await fetch(API_CANDIDATES[i], { headers: { Accept: "application/json" } });
            if (!response.ok) { continue; }
            return await response.json();
        } catch (err) {}
    }
    throw new Error("Price API unavailable");
}

async function poll() {
    try {
        var payload = await fetchPrices();
        if (payload.status === "ok") {
            allPrices = payload.prices;
            var latest = {};
            Object.entries(allPrices).forEach(function (entry) {
                var symbol = entry[0];
                var row = entry[1];
                var price = rowPrice(row);
                if (price == null) { return; }
                latest[symbol] = price;
                if (!hist[symbol]) { hist[symbol] = []; }
                hist[symbol].push(price);
                if (hist[symbol].length > HIST) { hist[symbol].shift(); }
                if (!hl[symbol]) { hl[symbol] = { h: price, l: price }; }
                if (price > hl[symbol].h) { hl[symbol].h = price; }
                if (price < hl[symbol].l) { hl[symbol].l = price; }
            });
            render(allPrices);
            if (sel) { updateDetail(); }
            $("dot").classList.remove("off");
            $("status").textContent = "Live";
            prev = latest;
        } else {
            $("dot").classList.add("off");
            $("status").textContent = payload.message || "Error";
        }
    } catch (err) {
        $("dot").classList.add("off");
        $("status").textContent = "Offline";
    }
}

$("q").addEventListener("input", function () { render(allPrices); });
document.querySelectorAll(".chip").forEach(function (button) {
    button.addEventListener("click", function () {
        document.querySelectorAll(".chip").forEach(function (chip) { chip.classList.remove("on"); });
        button.classList.add("on");
        filter = button.dataset.f;
        render(allPrices);
    });
});
document.querySelectorAll("th[data-s]").forEach(function (th) {
    th.addEventListener("click", function () {
        var key = th.dataset.s;
        if (sortK === key) { sortA = !sortA; } else { sortK = key; sortA = true; }
        document.querySelectorAll("th").forEach(function (cell) {
            cell.classList.remove("sorted");
            var arr = cell.querySelector(".arr");
            if (arr) { arr.textContent = ""; }
        });
        th.classList.add("sorted");
        th.querySelector(".arr").textContent = sortA ? "▲" : "▼";
        render(allPrices);
    });
});

setInterval(function () { $("clock").textContent = new Date().toLocaleTimeString(); }, 1000);

var themeBtn = $("theme-toggle");
var themeIco = $("theme-icon");
function updateThemeIcon(theme) {
    themeIco.innerHTML = theme === "dark"
        ? '<circle cx="12" cy="12" r="5"></circle><line x1="12" y1="1" x2="12" y2="3"></line><line x1="12" y1="21" x2="12" y2="23"></line><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line><line x1="1" y1="12" x2="3" y2="12"></line><line x1="21" y1="12" x2="23" y2="12"></line><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>'
        : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>';
}
updateThemeIcon(document.documentElement.getAttribute("data-theme") || "light");
themeBtn.addEventListener("click", function () {
    var theme = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    if (theme === "dark") { document.documentElement.setAttribute("data-theme", "dark"); } else { document.documentElement.removeAttribute("data-theme"); }
    localStorage.setItem("cdx-theme", theme);
    updateThemeIcon(theme);
});
window.addEventListener("storage", function (event) {
    if (event.key !== "cdx-theme") { return; }
    var theme = event.newValue === "dark" ? "dark" : "light";
    if (theme === "dark") { document.documentElement.setAttribute("data-theme", "dark"); } else { document.documentElement.removeAttribute("data-theme"); }
    updateThemeIcon(theme);
});

poll();
setInterval(poll, POLL);
})();
