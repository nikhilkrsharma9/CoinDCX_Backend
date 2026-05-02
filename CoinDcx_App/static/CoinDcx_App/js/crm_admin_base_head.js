(function () {
    var theme = localStorage.getItem("cdx-admin-theme") || "dark";
    document.documentElement.setAttribute("data-theme", theme);
})();
