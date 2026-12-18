import json

from pathlib import Path
from django.db import transaction
from django.utils.dateparse import parse_datetime
from DHT.models import Dht11


data = json.loads(
    Path("../mesures_reelles.json").read_text(
        encoding="utf-8"
    )
)

importe = 0
ignore = 0

with transaction.atomic():

    for row in data:

        if not row["date"]:
            ignore += 1
            continue

        date = parse_datetime(row["date"])
        temperature = row["temperature"]
        humidity = row["humidity"]

        if Dht11.objects.filter(
            date=date,
            temperature=temperature,
            humidity=humidity
        ).exists():

            ignore += 1
            continue

        mesure = Dht11.objects.create(
            temperature=temperature,
            humidity=humidity
        )

        Dht11.objects.filter(pk=mesure.pk).update(
            date=date
        )

        importe += 1

print("Mesures importées :", importe)
print("Mesures ignorées :", ignore)
print("Total :", Dht11.objects.count())