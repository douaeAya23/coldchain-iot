from django.db import transaction
from .models import Configuration, Incident, JournalIncident
from .notifications import notifier_incident

# Le compteur inclut la première mesure anormale.
# 1 : TECH ; 4 : TECH + MANAGER ; 7 : TECH + MANAGER + CEO.
PALIERS = {
    1: ("TECH",),
    4: ("TECH", "MANAGER"),
    7: ("TECH", "MANAGER", "CEO"),
}


@transaction.atomic
def traiter_mesure(mesure):
    temperature = mesure.temperature
    if temperature is None:
        return

    config = Configuration.actuelle()
    incident = Incident.objects.select_for_update().filter(en_cours=True).first()

    if temperature < config.temperature_min or temperature > config.temperature_max:
        if incident is None:
            incident = Incident.objects.create(
                debut=mesure.date,
                temperature_min=temperature,
                temperature_max=temperature,
                compteur_mesures=1,
                seuil_min=config.temperature_min,
                seuil_max=config.temperature_max,
            )
            JournalIncident.objects.create(
                incident=incident, type=JournalIncident.Type.OUVERTURE,
                message=f"Température : {temperature:g} °C. "
                        f"Seuils : {config.temperature_min:g}–{config.temperature_max:g} °C."
            )
        else:
            incident.temperature_min = min(incident.temperature_min, temperature)
            incident.temperature_max = max(incident.temperature_max, temperature)
            incident.compteur_mesures += 1
            incident.save(update_fields=[
                "temperature_min", "temperature_max", "compteur_mesures"
            ])

        mesure.incident = incident
        mesure.save(update_fields=["incident"])

        roles = PALIERS.get(incident.compteur_mesures)
        if roles:
            compteur = incident.compteur_mesures
            JournalIncident.objects.create(
                incident=incident, type=JournalIncident.Type.ALERTE,
                message=f"Palier {compteur} : {', '.join(roles)}."
            )
            transaction.on_commit(
                lambda pk=incident.pk, n=compteur, r=roles, t=temperature:
                    notifier_incident(pk, n, r, t)
            )

    elif incident is not None:
        mesure.incident = incident
        mesure.save(update_fields=["incident"])
        incident.cloturer(mesure.date)
        JournalIncident.objects.create(
            incident=incident, type=JournalIncident.Type.CLOTURE,
            message=f"Retour dans la plage normale : {temperature:g} °C."
        )
