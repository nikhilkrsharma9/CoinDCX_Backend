(function () {
    var theme = localStorage.getItem("cdx-theme") || "light";
    document.documentElement.setAttribute("data-theme", theme);
})();
