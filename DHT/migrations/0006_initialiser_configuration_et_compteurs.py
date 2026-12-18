from django.db import migrations
from django.db.models import Q


def initialiser(apps, schema_editor):
    Configuration = apps.get_model("DHT", "Configuration")
    Incident = apps.get_model("DHT", "Incident")
    Dht11 = apps.get_model("DHT", "Dht11")
    Configuration.objects.get_or_create(pk=1)

    # Les incidents existants utilisaient historiquement les seuils 2–8.
    # On compte seulement les mesures retrouvées, sans inventer de données.
    for incident in Incident.objects.all().iterator():
        mesures = Dht11.objects.filter(date__gte=incident.debut, incident__isnull=True)
        if incident.fin:
            mesures = mesures.filter(date__lte=incident.fin)
        anomalies = mesures.filter(Q(temperature__lt=2) | Q(temperature__gt=8))
        incident.compteur_mesures = anomalies.count()
        incident.save(update_fields=["compteur_mesures"])
        anomalies.update(incident=incident)


class Migration(migrations.Migration):
    dependencies = [
        ("DHT", "0005_configuration_journalincident_alter_incident_options_and_more"),
    ]
    operations = [
        migrations.RunPython(initialiser, migrations.RunPython.noop),
    ]
