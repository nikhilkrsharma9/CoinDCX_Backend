(function () {
    var btn = document.getElementById("admin-theme-toggle");
    var toastContainer = document.querySelector(".toast-container");

    if (btn) {
        btn.addEventListener("click", function () {
            var current = document.documentElement.getAttribute("data-theme");
            var next = current === "dark" ? "light" : "dark";
            document.documentElement.setAttribute("data-theme", next);
            localStorage.setItem("cdx-admin-theme", next);
        });
    }

    if (toastContainer) {
        setTimeout(function () {
            toastContainer.style.transition = "opacity 0.5s";
            toastContainer.style.opacity = "0";
            setTimeout(function () {
                toastContainer.remove();
            }, 500);
        }, 3000);
    }
})();
