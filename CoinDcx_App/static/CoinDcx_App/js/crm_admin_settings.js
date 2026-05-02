(function () {
    var lost = document.getElementById("global_lost_input");
    var back = document.getElementById("global_getback_input");

    if (!lost || !back) {
        return;
    }

    lost.addEventListener("input", function () {
        back.value = (100 - parseFloat(lost.value || 0)).toFixed(2);
    });
    back.addEventListener("input", function () {
        lost.value = (100 - parseFloat(back.value || 0)).toFixed(2);
    });
})();
