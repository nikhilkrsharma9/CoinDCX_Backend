(function () {
    var btn = document.getElementById("theme-btn");

    function apply(theme) {
        document.documentElement.setAttribute("data-theme", theme);
    }

    apply(localStorage.getItem("cdx-theme") || "dark");
    if (btn) {
        btn.addEventListener("click", function () {
            var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
            localStorage.setItem("cdx-theme", next);
            apply(next);
        });
    }
})();
