(function () {
    const monitor = document.getElementById("monitor");
    if (!monitor) return;
    const $ = id => document.getElementById(id);
    let timestamp = null;
    let incidentStart = null;
    let currentId = null;
    let inFlight = false;

    function updateAges() {
        const ageText = timestamp ? "Reçue il y a " + ColdChainTime.age(timestamp) : "Aucune mesure reçue";
        $("temp-time").textContent = ageText;
        $("hum-time").textContent = ageText;
        if (incidentStart) $("incident-age").textContent = "Ouvert depuis " + ColdChainTime.age(incidentStart);
    }

    function setAck(id, checked) {
        const el = $(id);
        el.textContent = checked ? "✓ Oui" : "Non";
        el.className = checked ? "ack-yes" : "ack-no";
    }

    function updateForm(incident) {
        const form = $("incident-form");
        if (!form) return;
        const nextId = incident ? String(incident.id) : null;
        if (currentId && currentId !== nextId &&
                ($("journal-message").value.trim() || $("ack-checkbox").checked)) {
            // Ne jamais déplacer silencieusement un brouillon vers un autre incident.
            form.querySelector("button").disabled = true;
            $("action-context").textContent = "Incident modifié — actualisez pour poursuivre.";
            return;
        }
        currentId = nextId;
        form.hidden = !incident;
        $("action-empty").hidden = Boolean(incident);
        $("action-context").textContent = incident ? "Incident #" + incident.id : "Aucun incident actif";
        if (!incident) return;
        $("incident-id").value = incident.id;
        $("ack-checkbox").disabled = !incident.peut_acquitter;
        if (!incident.peut_acquitter) $("ack-checkbox").checked = false;
        $("ack-feedback").hidden = incident.peut_acquitter;
        form.querySelector("button").disabled = false;
    }

    async function loadLatest() {
        if (inFlight) return;
        inFlight = true;
        try {
            const response = await fetch(monitor.dataset.latestUrl, { cache: "no-store" });
            if (response.redirected) {
                $("monitor-feedback").textContent = "Session expirée. Rechargez la page pour vous connecter.";
                return;
            }
            if (!response.ok) throw new Error("HTTP " + response.status);
            const data = await response.json();
            timestamp = data.timestamp;
            $("temp").textContent = data.temperature == null ? "-- °C" : data.temperature + " °C";
            $("hum").textContent = data.humidity == null ? "-- %" : data.humidity + " %";
            $("temp-range").textContent = "Plage normale : " + data.seuil_min + " à " + data.seuil_max + " °C";
            $("closed-count").textContent = data.nombre_clotures;

            const incident = data.incident;
            const card = $("active-card");
            card.classList.remove("status-neutral", "status-good", "status-bad");
            $("active-summary").hidden = !incident;
            incidentStart = incident ? incident.debut : null;

            if (incident) {
                card.classList.add("status-bad");
                card.href = monitor.dataset.detailUrl.replace(/\/0\/$/, "/" + incident.id + "/");
                $("incident-status").textContent = "Incident en cours";
                $("incident-count").textContent = incident.compteur;
                setAck("active-ack1", incident.ack1);
                setAck("active-ack2", incident.ack2);
                setAck("active-ack3", incident.ack3);
            } else {
                const valid = data.temperature !== null;
                card.classList.add(valid ? "status-good" : "status-neutral");
                card.href = monitor.dataset.historyUrl;
                $("incident-status").textContent = valid ? "Pas d'incident" : "Température indisponible";
                $("incident-age").textContent = valid ? "Aucun incident ouvert" : "État à confirmer";
            }

            updateForm(incident);
            updateAges();
            $("monitor-feedback").textContent = timestamp
                ? "Dernière réception : " + ColdChainTime.local(timestamp)
                : "En attente de la première mesure";
        } catch (error) {
            $("monitor-feedback").textContent = "Actualisation impossible. Dernières données affichées.";
            console.error(error);
        } finally {
            inFlight = false;
        }
    }
    loadLatest();
    setInterval(loadLatest, 10000);
    setInterval(updateAges, 1000);
})();
