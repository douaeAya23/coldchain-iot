function initHistory(metric, label, unit, color) {
    const root = document.getElementById("history");
    if (!root) return;

    const $ = id => document.getElementById(id);
    const MINUTE = 60000;
    const HOUR = 60 * MINUTE;
    const DAY = 24 * HOUR;
    const formatNumber = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
    const fullDate = new Intl.DateTimeFormat("fr-FR", {
        day: "2-digit", month: "2-digit", year: "numeric",
        hour: "2-digit", minute: "2-digit", second: "2-digit"
    });
    const shortDate = new Intl.DateTimeFormat("fr-FR", {
        day: "2-digit", month: "short", year: "numeric",
        hour: "2-digit", minute: "2-digit"
    });
    const controls = ["fit-data", "full-period", "zoom-in", "zoom-out", "reset-zoom"];
    const presets = root.querySelectorAll(".filter-btn");
    let chart = null;
    let controller = null;
    let exportQuery = null;
    let rawRows = [];
    let fitBounds = null;
    let fullBounds = null;
    let loading = false;

    $("chart-title").textContent = "Évolution — " + label;
    $("history-chart").setAttribute("aria-label", "Historique : " + label);

    function inputValue(date) {
        const offset = date.getTimezoneOffset() * MINUTE;
        return new Date(date.getTime() - offset).toISOString().slice(0, 16);
    }

    function minusMonths(date, months) {
        const result = new Date(date);
        const day = result.getDate();
        result.setDate(1);
        result.setMonth(result.getMonth() - months);
        result.setDate(Math.min(day, new Date(result.getFullYear(), result.getMonth() + 1, 0).getDate()));
        return result;
    }

    function selectPreset(period) {
        presets.forEach(button => {
            const active = button.dataset.period === period;
            button.classList.toggle("active", active);
            button.setAttribute("aria-pressed", String(active));
        });
    }

    function setPeriod(period) {
        const end = new Date(Math.ceil(Date.now() / MINUTE) * MINUTE);
        let start = new Date(end);
        if (period === "24h") start = new Date(+end - DAY);
        if (period === "7d") start.setDate(start.getDate() - 7);
        if (period === "1m") start = minusMonths(end, 1);
        if (period === "3m") start = minusMonths(end, 3);
        if (period === "1y") start = minusMonths(end, 12);
        $("start-date").value = inputValue(start);
        $("end-date").value = inputValue(end);
        selectPreset(period);
    }

    function getQuery() {
        const start = new Date($("start-date").value);
        const end = new Date($("end-date").value);
        if (!Number.isFinite(+start) || !Number.isFinite(+end) || start >= end) {
            throw new Error("Choisissez une période valide.");
        }
        return new URLSearchParams({
            metric, start: start.toISOString(), end: end.toISOString()
        });
    }

    function normalizeRows(rows) {
        return rows.map(row => ({
            x: Date.parse(row.date),
            y: row.value == null || row.value === "" || !Number.isFinite(Number(row.value))
                ? null : Number(row.value)
        })).filter(row => Number.isFinite(row.x)).sort((a, b) => a.x - b.x);
    }

    function numberWithUnit(value) {
        return value == null ? "—" : formatNumber.format(value) + " " + unit;
    }

    function updateStats(valid) {
        const last = valid[valid.length - 1];
        let min = null, max = null, sum = 0;
        for (const point of valid) {
            min = min == null ? point.y : Math.min(min, point.y);
            max = max == null ? point.y : Math.max(max, point.y);
            sum += point.y;
        }
        $("stat-last").textContent = numberWithUnit(last?.y);
        $("stat-min").textContent = numberWithUnit(min);
        $("stat-max").textContent = numberWithUnit(max);
        $("stat-avg").textContent = numberWithUnit(valid.length ? sum / valid.length : null);
        $("stat-last-time").textContent = last ? fullDate.format(last.x) : "Sur la période";
    }

    function aggregate(rows, mode) {
        const bins = new Map();
        for (const point of rows) {
            const date = new Date(point.x);
            if (mode === "day") {
                date.setHours(0, 0, 0, 0);
            } else {
                // Heure locale, en conservant le décalage de la mesure (passage heure d'été).
                const offset = date.getTimezoneOffset() * MINUTE;
                date.setTime(Math.floor((point.x - offset) / HOUR) * HOUR + offset);
            }
            const key = +date;
            if (!bins.has(key)) bins.set(key, { x: key, n: 0, sum: 0, min: Infinity, max: -Infinity });
            const bin = bins.get(key);
            bin.n++;
            bin.sum += point.y;
            bin.min = Math.min(bin.min, point.y);
            bin.max = Math.max(bin.max, point.y);
        }
        return Array.from(bins.values(), bin => ({
            x: bin.x, y: bin.sum / bin.n, n: bin.n, min: bin.min, max: bin.max
        })).sort((a, b) => a.x - b.x);
    }

    function withGaps(rows, maxGap) {
        const result = [];
        let previous = null;
        for (const point of rows) {
            if (point.y == null) {
                // Une mesure absente coupe explicitement la ligne.
                if (previous) result.push({ x: point.x, y: null });
                previous = null;
                continue;
            }
            if (previous && (point.bucketStart ?? point.x) - (previous.bucketStart ?? previous.x) > maxGap) {
                result.push({ x: (previous.x + point.x) / 2, y: null });
            }
            result.push({ ...point });
            previous = point;
        }
        return result;
    }

    function makeFitBounds(valid, bounds) {
        const first = valid[0].x;
        const last = valid[valid.length - 1].x;
        const padding = Math.max((last - first) * 0.04, MINUTE);
        if (first === last) {
            return {
                min: Math.max(bounds.min, first - 30 * MINUTE),
                max: Math.min(bounds.max, last + 30 * MINUTE)
            };
        }
        return {
            min: Math.max(bounds.min, first - padding),
            max: Math.min(bounds.max, last + padding)
        };
    }

    function updateWindowText() {
        if (!chart) return;
        const { min, max } = chart.scales.x;
        $("chart-window").textContent =
            "Fenêtre affichée : " + shortDate.format(min) + " → " + shortDate.format(max);
    }

    function setWindow(bounds) {
        if (!chart || !bounds) return;
        if (typeof chart.zoomScale === "function") {
            chart.zoomScale("x", bounds, "none");
        } else {
            chart.options.scales.x.min = bounds.min;
            chart.options.scales.x.max = bounds.max;
            chart.update("none");
        }
        updateWindowText();
    }

    function zoomBy(factor) {
        if (!chart || !fullBounds) return;
        const { min, max } = chart.scales.x;
        const entire = fullBounds.max - fullBounds.min;
        const minSpan = Math.min(MINUTE, entire);
        const width = Math.max(minSpan, Math.min(entire, (max - min) / factor));
        let left = (min + max) / 2 - width / 2;
        left = Math.max(fullBounds.min, Math.min(left, fullBounds.max - width));
        setWindow({ min: left, max: left + width });
    }

    function setControls(enabled) {
        controls.forEach(id => { $(id).disabled = !enabled; });
    }

    function clearChart(message) {
        if (chart) chart.destroy();
        chart = null;
        $("chart-empty").hidden = false;
        $("chart-empty-text").textContent = message;
        $("chart-window").textContent = "";
        $("gap-note").textContent = "";
        setControls(false);
    }

    function renderChart() {
        const mode = $("resolution").value;
        const valid = rawRows.filter(point => point.y != null);
        updateStats(valid);
        const invalid = rawRows.length - valid.length;
        const countMessage = formatNumber.format(valid.length) + " mesure(s) valide(s)"
            + (invalid ? " · " + formatNumber.format(invalid) + " indisponible(s)" : "");

        if (!valid.length) {
            clearChart("Aucune mesure valide pour cette période. Essayez une autre plage de dates.");
            $("chart-status").textContent = countMessage;
            return;
        }
        if (typeof Chart === "undefined") {
            clearChart("Graphique indisponible : vérifiez la connexion à Chart.js.");
            $("chart-status").textContent = countMessage;
            return;
        }

        if (chart) chart.destroy();
        $("chart-empty").hidden = true;

        let displayed = mode === "raw" ? rawRows : aggregate(valid, mode);
        // Les agrégats sont placés au début de leur créneau, ou au début
        // de la période pour le premier créneau partiel.
        if (mode !== "raw") displayed = displayed.map(point => ({
            ...point, bucketStart: point.x, x: Math.max(point.x, fullBounds.min)
        }));
        const gap = mode === "raw" ? HOUR : mode === "hour" ? HOUR * 1.5 : DAY * 1.5;
        const points = withGaps(displayed, gap);
        const plotted = points.filter(point => point.y != null);
        const smooth = points.length <= 2000
            && plotted.every((point, index) => index === 0 || point.x > plotted[index - 1].x);
        fitBounds = makeFitBounds(plotted, fullBounds);

        $("chart-status").textContent = countMessage +
            (mode === "raw" ? "" : " · " + formatNumber.format(plotted.length) + " moyenne(s) affichée(s)");
        $("gap-note").textContent = mode === "raw"
            ? "Ligne interrompue si une mesure manque ou si l'écart dépasse 1 h."
            : "Moyennes calculées sur les mesures disponibles. Créneaux vides non reliés. Export : données brutes.";

        const dayTicks = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "short", year: "2-digit" });
        const hourTicks = new Intl.DateTimeFormat("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
        const minuteTicks = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        const sparsePoints = plotted.length <= 140;
        const graphLabel = mode === "raw" ? label : label + " moyenne";
        let gradient = null, gradientTop = null, gradientBottom = null;

        chart = new Chart($("history-chart"), {
            type: "line",
            data: {
                datasets: [{
                    label: graphLabel,
                    data: points,
                    borderColor: color,
                    backgroundColor: context => {
                        const area = context.chart.chartArea;
                        if (!area) return color + "24";
                        if (!gradient || area.top !== gradientTop || area.bottom !== gradientBottom) {
                            gradientTop = area.top;
                            gradientBottom = area.bottom;
                            gradient = context.chart.ctx.createLinearGradient(0, area.top, 0, area.bottom);
                            gradient.addColorStop(0, color + "50");
                            gradient.addColorStop(1, color + "03");
                        }
                        return gradient;
                    },
                    borderWidth: 2.5,
                    borderCapStyle: "round",
                    borderJoinStyle: "round",
                    fill: "start",
                    spanGaps: false,
                    tension: 0,
                    cubicInterpolationMode: smooth ? "monotone" : "default",
                    pointRadius: context => {
                        const i = context.dataIndex;
                        if (points[i]?.y == null) return 0;
                        const isolated = points[i - 1]?.y == null && points[i + 1]?.y == null;
                        return sparsePoints || isolated ? 3 : 0;
                    },
                    pointBackgroundColor: color,
                    pointBorderColor: "#fff",
                    pointBorderWidth: 1,
                    pointHoverRadius: 6,
                    pointHoverBorderWidth: 2,
                    pointHitRadius: 8
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                locale: "fr-FR",
                parsing: false,
                animation: points.length <= 2000 ? { duration: 220 } : false,
                interaction: { mode: "nearest", intersect: false, axis: "x" },
                layout: { padding: { top: 8, right: 12 } },
                scales: {
                    x: {
                        type: "linear", min: fitBounds.min, max: fitBounds.max,
                        ticks: {
                            color: "#64748b", maxTicksLimit: 8, maxRotation: 0,
                            callback: function(value) {
                                const span = this.max - this.min;
                                return (span <= 15 * MINUTE ? minuteTicks
                                    : span <= 2 * DAY ? hourTicks : dayTicks).format(value);
                            }
                        },
                        grid: { display: false },
                        border: { color: "#dbe4ee" }
                    },
                    y: {
                        grace: "10%",
                        title: { display: true, text: unit, color: "#64748b" },
                        ticks: { color: "#64748b", maxTicksLimit: 7 },
                        grid: { color: "#eaf0f6" },
                        border: { display: false }
                    }
                },
                plugins: {
                    legend: { display: false },
                    // Ne pas décimer les points : les marqueurs null de coupure doivent rester.
                    decimation: { enabled: false },
                    tooltip: {
                        backgroundColor: "#13283e",
                        titleColor: "#fff",
                        bodyColor: "#e2e8f0",
                        padding: 12,
                        cornerRadius: 10,
                        displayColors: false,
                        callbacks: {
                            title: items => items.length
                                ? fullDate.format(items[0].raw.bucketStart ?? items[0].parsed.x) : "",
                            label: item => graphLabel + " : " + numberWithUnit(item.parsed.y),
                            afterLabel: item => item.raw.n == null ? [] : [
                                item.raw.n + " mesure(s)",
                                "Min : " + numberWithUnit(item.raw.min),
                                "Max : " + numberWithUnit(item.raw.max)
                            ]
                        }
                    },
                    zoom: {
                        limits: { x: { min: fullBounds.min, max: fullBounds.max, minRange: Math.min(MINUTE, fullBounds.max - fullBounds.min) } },
                        pan: { enabled: true, mode: "x", onPanComplete: updateWindowText },
                        zoom: {
                            wheel: { enabled: true, modifierKey: "ctrl" },
                            pinch: { enabled: true },
                            mode: "x",
                            onZoomComplete: updateWindowText
                        }
                    }
                }
            }
        });

        $("zoom-help").textContent = typeof chart.zoomScale === "function"
            ? "Ctrl + molette pour zoomer · Glisser pour déplacer · Horaires locaux."
            : "Utilisez les boutons + et − pour zoomer · Horaires locaux.";
        setControls(true);
        updateWindowText();
    }

    async function load() {
        if (controller) controller.abort();
        controller = new AbortController();
        const signal = controller.signal;
        loading = true;
        exportQuery = null;
        rawRows = [];
        updateStats([]);
        $("chart-status").textContent = "Chargement…";
        $("export-csv").disabled = true;
        $("resolution").disabled = true;
        clearChart("Chargement des mesures…");
        try {
            const query = getQuery();
            const response = await fetch(root.dataset.historyUrl + "?" + query, { signal, cache: "no-store" });
            if (response.redirected) throw new Error("Session expirée. Reconnectez-vous.");
            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Impossible de charger les mesures.");
            if (signal.aborted) return;
            if (!Array.isArray(data.data)) throw new Error("Réponse de l'API inattendue.");
            fullBounds = { min: Date.parse(query.get("start")), max: Date.parse(query.get("end")) };
            rawRows = normalizeRows(data.data);
            exportQuery = query;
            $("export-csv").disabled = false;
            $("resolution").disabled = false;
            renderChart();
        } catch (error) {
            if (signal.aborted || error.name === "AbortError") return;
            clearChart("Impossible d'afficher le graphique.");
            $("chart-status").textContent = error.message;
        } finally {
            if (!signal.aborted) loading = false;
        }
    }

    presets.forEach(button => button.addEventListener("click", () => {
        setPeriod(button.dataset.period);
        load();
    }));
    $("filter-form").addEventListener("submit", event => {
        event.preventDefault();
        selectPreset(null);
        load();
    });
    $("resolution").addEventListener("change", () => {
        if (!loading && exportQuery) renderChart();
    });
    $("fit-data").addEventListener("click", () => setWindow(fitBounds));
    $("full-period").addEventListener("click", () => setWindow(fullBounds));
    $("reset-zoom").addEventListener("click", () => setWindow(fitBounds));
    $("zoom-in").addEventListener("click", () => zoomBy(1.5));
    $("zoom-out").addEventListener("click", () => zoomBy(1 / 1.5));
    $("export-csv").addEventListener("click", () => {
        if (exportQuery) location.href = root.dataset.exportUrl + "?" + exportQuery;
    });
    setPeriod("24h");
    load();
}
