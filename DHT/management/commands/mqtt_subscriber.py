import json

import paho.mqtt.client as mqtt

from django.conf import settings
from django.core.management.base import BaseCommand
from DHT.serializers import DHT11serialize
from django.db import transaction
from DHT.services import traiter_mesure


def on_connect(client, userdata, flags, reason_code, properties):

    if reason_code == 0:
        client.subscribe(settings.MQTT_TOPIC_DHT, qos=1)

        print("MQTT connecté")
        print(f"Topic : {settings.MQTT_TOPIC_DHT}")

    else:
        print(f"Erreur MQTT : {reason_code}")


def on_message(client, userdata, msg):

    try:
        # Réception du message MQTT
        payload = msg.payload.decode("utf-8")

        print(f"Topic reçu : {msg.topic}")
        print(f"Message reçu : {payload}")

        # Conversion du JSON
        data = json.loads(payload)

        # Validation des données
        serializer = DHT11serialize(data=data)

        if serializer.is_valid():

            # Enregistrement dans SQLite
            with transaction.atomic():
                mesure = serializer.save()
                traiter_mesure(mesure)

            print("Donnée enregistrée")
            print(f"Temperature : {mesure.temperature} °C")
            print(f"Humidite : {mesure.humidity} %")

        else:
            print(f"Données invalides : {serializer.errors}")

    except Exception as e:
        print(f"Erreur message : {e}")


class Command(BaseCommand):

    help = "Subscriber MQTT pour DHT11"

    def handle(self, *args, **kwargs):

        client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="django-dht"
        )

        client.on_connect = on_connect
        client.on_message = on_message

        client.connect(
            settings.MQTT_HOST,
            settings.MQTT_PORT,
            60
        )

        try:
            client.loop_forever()

        except KeyboardInterrupt:
            print("\nArrêt du subscriber MQTT")

        finally:
            client.disconnect()