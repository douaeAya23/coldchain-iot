(function () {
    function age(iso) {
        if (!iso) return "—";
        const seconds = Math.max(0, Math.floor((Date.now() - Date.parse(iso)) / 1000));
        if (!Number.isFinite(seconds)) return "—";
        if (seconds < 60) return seconds + " s";
        const minutes = Math.floor(seconds / 60);
        if (minutes < 60) return minutes + " min " + (seconds % 60) + " s";
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return hours + " h " + (minutes % 60) + " min";
        return Math.floor(hours / 24) + " j " + (hours % 24) + " h";
    }
    function local(iso) {
        return iso && Number.isFinite(Date.parse(iso))
            ? new Date(iso).toLocaleString("fr-FR") : "—";
    }
    function update() {
        document.querySelectorAll("[data-local-date]").forEach(el => {
            el.textContent = local(el.dataset.localDate);
        });
        document.querySelectorAll("[data-age]").forEach(el => {
            el.textContent = age(el.dataset.age);
        });
    }
    window.ColdChainTime = { age, local };
    update();
    setInterval(update, 1000);
})();
