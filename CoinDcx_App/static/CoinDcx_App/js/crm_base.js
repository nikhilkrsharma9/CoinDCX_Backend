(function () {
    var btn = document.getElementById("theme-toggle");
    var ico = document.getElementById("theme-icon");
    var SUN = '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/>';
    var MOON = '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
    var prices = { btc: 94242, eth: 3280, sol: 148, bnb: 412 };
    var changes = { btc: 2.31, eth: -1.04, sol: 4.52, bnb: 0.87 };

    function applyTheme(theme) {
        document.documentElement.setAttribute("data-theme", theme);
        if (ico) {
            ico.innerHTML = theme === "dark" ? SUN : MOON;
        }
        if (btn) {
            btn.title = theme === "dark" ? "Switch to Light" : "Switch to Dark";
        }
    }

    function updateTicker() {
        function jitter(price) {
            return price * (1 + (Math.random() - 0.5) * 0.001);
        }
        function fmtPrice(price) {
            return price.toLocaleString("en", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        }
        function fmtChange(change) {
            return (change >= 0 ? "+" : "") + change.toFixed(2) + "%";
        }
        function setTicker(id, price, change) {
            var priceEl = document.getElementById("tk-" + id);
            var changeEl = document.getElementById("tk-" + id + "-ch");
            if (priceEl) {
                priceEl.textContent = fmtPrice(price);
            }
            if (changeEl) {
                changeEl.textContent = fmtChange(change);
                changeEl.className = "t-ch " + (change >= 0 ? "up" : "dn");
            }
        }

        prices.btc = jitter(prices.btc);
        prices.eth = jitter(prices.eth);
        prices.sol = jitter(prices.sol);
        prices.bnb = jitter(prices.bnb);

        setTicker("btc", prices.btc, changes.btc);
        setTicker("eth", prices.eth, changes.eth);
        setTicker("sol", prices.sol, changes.sol);
        setTicker("bnb", prices.bnb, changes.bnb);
    }

    applyTheme(document.documentElement.getAttribute("data-theme") || "light");
    if (btn) {
        btn.addEventListener("click", function () {
            var current = document.documentElement.getAttribute("data-theme");
            var next = current === "dark" ? "light" : "dark";
            localStorage.setItem("cdx-theme", next);
            applyTheme(next);
        });
    }

    updateTicker();
    setInterval(updateTicker, 2000);
})();
