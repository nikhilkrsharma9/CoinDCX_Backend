(function () {
    window.copyReferral = function (code) {
        navigator.clipboard.writeText(code);
        alert("Referral code copied: " + code);
    };
})();
