(function () {
    var globalLost = document.getElementById("global_lost_input");
    var globalBack = document.getElementById("global_getback_input");

    if (globalLost && globalBack) {
        globalLost.addEventListener("input", function () {
            globalBack.value = (100 - parseFloat(globalLost.value || 0)).toFixed(2);
        });
        globalBack.addEventListener("input", function () {
            globalLost.value = (100 - parseFloat(globalBack.value || 0)).toFixed(2);
        });
    }

    document.querySelectorAll(".user-lost-input").forEach(function (input) {
        input.addEventListener("input", function (event) {
            var pid = event.target.getAttribute("data-pid");
            var backInput = document.getElementById("user-back-" + pid);
            if (backInput) {
                backInput.value = (100 - parseFloat(event.target.value || 0)).toFixed(2);
            }
        });
    });

    document.querySelectorAll(".user-back-input").forEach(function (input) {
        input.addEventListener("input", function (event) {
            var pid = event.target.getAttribute("data-pid");
            var lostInput = document.querySelector('.user-lost-input[data-pid="' + pid + '"]');
            if (lostInput) {
                lostInput.value = (100 - parseFloat(event.target.value || 0)).toFixed(2);
            }
        });
    });
})();
