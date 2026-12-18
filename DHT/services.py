from .models import Incident


def traiter_mesure(mesure):
    temperature = mesure.temperature

    if temperature is None:
        return

    incident = Incident.objects.filter(en_cours=True).first()

    if temperature < 2 or temperature > 8:

        if incident is None:
            Incident.objects.create(
                debut=mesure.date,
                temperature_min=temperature,
                temperature_max=temperature
            )

        else:
            incident.temperature_min = min(
                incident.temperature_min,
                temperature
            )

            incident.temperature_max = max(
                incident.temperature_max,
                temperature
            )

            incident.save(update_fields=[
                "temperature_min",
                "temperature_max"
            ])

    elif incident is not None:
        incident.cloturer(mesure.date)