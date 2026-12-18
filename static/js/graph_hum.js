async function loadHumHistory() {
const res = await fetch("/list/");
const json = await res.json();

const labels = json.data.map(
    row => new Date(row.date).toLocaleTimeString()
);
const hums = json.data.map(row => row.humidity);
    new Chart(document.getElementById("humChart"), {
        type: "line",
        data: {
            labels: labels,
            datasets: [{
                label: "Humidité (%)",
                data: hums,
                borderColor: "blue",
                borderWidth: 2,
                fill: false
            }]
        }
    });
}

loadHumHistory();