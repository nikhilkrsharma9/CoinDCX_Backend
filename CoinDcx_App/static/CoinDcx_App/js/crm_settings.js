(function () {
    window.showPane = function (id, el) {
        document.querySelectorAll(".settings-pane").forEach(function (pane) {
            pane.style.display = "none";
        });
        var activePane = document.getElementById("pane-" + id);
        if (activePane) {
            activePane.style.display = "block";
        }
        document.querySelectorAll(".settings-nav-item").forEach(function (nav) {
            nav.classList.remove("active");
        });
        if (el) {
            el.classList.add("active");
        }
    };

    window.toggleApiKey = function () {
        var input = document.getElementById("api-key-input");
        if (input) {
            input.type = input.type === "password" ? "text" : "password";
        }
    };

    window.copyVal = function (val) {
        navigator.clipboard.writeText(val);
        alert("Copied to clipboard");
    };

    window.addEventListener("load", function () {
        var hash = window.location.hash.replace("#", "");
        if (!hash) {
            return;
        }
        var navItem = Array.from(document.querySelectorAll(".settings-nav-item")).find(function (item) {
            return item.href.includes(hash);
        });
        if (navItem) {
            window.showPane(hash, navItem);
        }
    });
})();
