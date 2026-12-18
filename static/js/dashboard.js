async function loadLatest() {
    try {
        const res = await fetch("/latest/json/");
        if (!res.ok) {
    return;
}
        const data = await res.json();

        document.getElementById("temp").textContent =
            data.temperature == null
                ? "-- °C"
                : data.temperature + " °C";

       document.getElementById("hum").textContent =
    data.humidity == null
        ? "-- %"
        : data.humidity + " %";

        const date = new Date(data.timestamp);
        const diffSec = Math.round(
            (Date.now() - date.getTime()) / 1000
        );

        document.getElementById("temp-time").textContent =
            "il y a : " + diffSec + " secondes (" +
            date.toLocaleTimeString() + ")";

        document.getElementById("hum-time").textContent =
            "il y a : " + diffSec + " secondes (" +
            date.toLocaleTimeString() + ")";

    } catch (e) {
        console.log("Erreur API :", e);
    }
}

loadLatest();
setInterval(loadLatest, 5000);