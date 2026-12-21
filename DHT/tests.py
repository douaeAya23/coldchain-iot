import os
import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .management.commands.mqtt_subscriber import on_message
from .models import Configuration, Dht11, Incident, JournalIncident, Operateur

@patch.dict(os.environ, {
    "COLDCHAIN_WEBHOOK_KEY": "test-webhook-key"
})
class ColdChainTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.tech = get_user_model().objects.create_user(username="tech", password="test-pass")
        self.manager = get_user_model().objects.create_user(username="manager", password="test-pass")
        self.ceo = get_user_model().objects.create_user(username="ceo", password="test-pass")
        for user, role in [(self.tech, "TECH"), (self.manager, "MANAGER"), (self.ceo, "CEO")]:
            Operateur.objects.create(user=user, role=role, telephone="000")

    def mesure(self, t, h=50):
        response = self.client.post(reverse("dht-create"), {"temperature": t, "humidity": h}, content_type="application/json", HTTP_X_COLDCHAIN_KEY="test-webhook-key")
        self.assertEqual(response.status_code, 201)
        return response

    def test_lifecycle_and_threshold_boundaries(self):
        self.mesure(5)
        self.mesure(2)
        self.mesure(8)
        self.assertFalse(Incident.objects.exists())
        for t in [9, 11, 1, None]:
            self.mesure(t)
        i = Incident.objects.get()
        self.assertTrue(i.en_cours)
        self.assertEqual(i.compteur_mesures, 3)
        self.assertEqual((i.temperature_min, i.temperature_max), (1, 11))
        self.mesure(6)
        i.refresh_from_db()
        self.assertFalse(i.en_cours)
        self.assertIsNotNone(i.duree)
        self.assertEqual(i.compteur_mesures, 3)
        self.assertEqual(i.mesures.count(), 4)
        self.mesure(9)
        self.assertEqual(Incident.objects.count(), 2)
        self.assertEqual(Incident.objects.get(en_cours=True).compteur_mesures, 1)

    def test_escalation_exactly_at_1_4_7(self):
        with patch("DHT.services.notifier_incident") as notify:
            with self.captureOnCommitCallbacks(execute=True):
                for _ in range(8):
                    self.mesure(9)
        self.assertEqual([c.args[1] for c in notify.call_args_list], [1, 4, 7])
        self.assertEqual([c.args[2] for c in notify.call_args_list], [
            ("TECH",), ("TECH", "MANAGER"), ("TECH", "MANAGER", "CEO")
        ])

    def test_simulated_alert_is_logged(self):
        with self.captureOnCommitCallbacks(execute=True):
            self.mesure(9)
        self.assertTrue(JournalIncident.objects.filter(message__contains="Envoi simulé").exists())

    def test_config_change_and_humidity_independence(self):
        config = Configuration.actuelle()
        config.temperature_min = 20
        config.temperature_max = 30
        config.save()
        self.mesure(25, 99)
        self.assertFalse(Incident.objects.exists())
        self.mesure(18, 50)
        i = Incident.objects.get()
        self.assertEqual((i.seuil_min, i.seuil_max), (20, 30))
        self.mesure(30, 100)
        i.refresh_from_db()
        self.assertFalse(i.en_cours)

    def test_single_open_constraint(self):
        self.mesure(9)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Incident.objects.create(debut=timezone.now(), temperature_min=9, temperature_max=9)

    def test_mqtt_callback_same_service(self):
        message = SimpleNamespace(topic="sensors/test/dht11", payload=json.dumps({"temperature": 10, "humidity": 50}).encode())
        on_message(None, None, message)
        self.assertTrue(Incident.objects.get().en_cours)
        self.mesure(6)
        self.assertFalse(Incident.objects.get().en_cours)

    def test_ack_comment_and_legacy_duplicate(self):
        self.mesure(9)
        i = Incident.objects.get()
        self.client.force_login(self.tech)
        action = reverse("incident_action")
        self.assertEqual(self.client.post(action, {"incident_id": i.pk, "ack": "on", "message": "Vu"}).status_code, 302)
        self.assertEqual(self.client.post(action, {"incident_id": i.pk, "ack": "on", "message": "Modifier"}).status_code, 403)
        self.assertEqual(self.client.post(action, {"incident_id": i.pk, "message": "Intervention"}).status_code, 302)
        self.assertEqual(self.client.post(reverse("ack", args=[i.pk]), {"message": "Autre"}).status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(action, {"incident_id": i.pk, "ack": "on", "message": "Manager"}).status_code, 302)
        self.client.force_login(self.ceo)
        self.client.post(action, {"incident_id": i.pk, "ack": "on", "message": "CEO"})
        i.refresh_from_db()
        self.assertTrue(i.ack1 and i.ack2 and i.ack3)
        self.assertEqual(i.message1, "Vu")
        self.assertEqual(i.journal.filter(type="ACK").count(), 3)
        self.assertEqual(i.journal.filter(type="COMMENTAIRE").count(), 1)
        self.assertEqual(self.client.get(reverse("incident_detail", args=[i.pk])).status_code, 200)
        self.mesure(6)
        self.assertEqual(self.client.post(action, {"incident_id": i.pk, "message": "Après fin"}).status_code, 403)

    def test_api_read_only_history_and_local_filters(self):
        self.mesure(5, 65)
        self.assertEqual(self.client.get(reverse("historique_json")).status_code, 302)
        self.client.force_login(self.tech)
        now = timezone.now()
        params = {"metric": "humidity", "start": (now - timedelta(hours=1)).isoformat(), "end": (now + timedelta(minutes=1)).isoformat()}
        response = self.client.get(reverse("historique_json"), params)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"][0]["value"], 65)
        self.assertEqual(self.client.post(reverse("historique_json"), params).status_code, 405)
        self.assertEqual(self.client.get(reverse("historique_json"), {"metric": "invalid"}).status_code, 400)
        csv_response = self.client.get(reverse("historique_csv"), params)
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn(b"humidity", csv_response.content)
        self.assertEqual(self.client.get(reverse("dht-list")).status_code, 200)

    def test_dashboard_and_templates(self):
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.client.force_login(self.tech)
        self.assertIsNone(self.client.get(reverse("latest_json")).json()["timestamp"])
        self.mesure(9)
        data = self.client.get(reverse("latest_json")).json()
        self.assertEqual(data["temperature"], 9)
        self.assertEqual(data["incident"]["compteur"], 1)
        for url in ["dashboard", "graph_temp", "graph_hum", "incidents", "latest"]:
            self.assertEqual(self.client.get(reverse(url)).status_code, 200)
        self.assertContains(self.client.get(reverse("graph_hum")), 'data-metric="humidity"')
        no_profile = get_user_model().objects.create_user(username="other", password="test")
        self.client.force_login(no_profile)
        self.assertEqual(self.client.get(reverse("incidents")).status_code, 403)
        self.assertEqual(self.client.post(reverse("incident_action"), {"incident_id": 1, "ack": "on"}).status_code, 403)

    def test_legacy_ack_date_not_invented(self):
        self.mesure(9)
        i = Incident.objects.get()
        Incident.objects.filter(pk=i.pk).update(ack1=True, message1="Ancien")
        self.client.force_login(self.tech)
        self.assertContains(self.client.get(reverse("incident_detail", args=[i.pk])), "Date non enregistrée")
