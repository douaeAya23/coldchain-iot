import logging

import telebot
from django.conf import settings
from django.core.mail import send_mail

from .models import Incident, JournalIncident, Operateur

logger = logging.getLogger(__name__)


def notifier_incident(incident_id, compteur, roles, temperature):
    """Après commit uniquement. Une erreur de notification ne supprime pas la mesure."""
    incident = Incident.objects.get(pk=incident_id)
    message = (
        f"Cold Chain — Incident #{incident_id}\n"
        f"Température : {temperature:g} °C. "
        f"Mesures anormales consécutives : {compteur}."
    )

    if not settings.COLDCHAIN_NOTIFICATIONS_ENABLED:
        JournalIncident.objects.create(
            incident=incident, type=JournalIncident.Type.ALERTE,
            message="Envoi simulé (notifications réelles désactivées)."
        )
        return

    for role in roles:
        profil = Operateur.objects.select_related("user").filter(role=role).first()

        # Les coordonnées du profil priment. Les variables déjà existantes
        # restent utilisables pour un destinataire de test commun.
        email = (profil.user.email if profil else "") or settings.ALERT_EMAIL
        token = (profil.token_telegram if profil else "") or settings.TELEGRAM_TOKEN
        chat_id = (profil.chat_id_telegram if profil else "") or settings.TELEGRAM_CHAT_ID
        resultats = []

        if settings.GMAIL_USER and email:
            try:
                nb = send_mail(
                    subject="Alerte Cold Chain", message=message,
                    from_email=settings.GMAIL_USER, recipient_list=[email],
                    fail_silently=False
                )
                resultats.append("Gmail envoyé" if nb else "Gmail non envoyé")
            except Exception:
                logger.warning("Gmail : échec de notification pour %s", role)
                resultats.append("Gmail : échec")
        else:
            resultats.append("Gmail non configuré")

        if token and chat_id:
            try:
                telebot.TeleBot(token).send_message(chat_id, message, timeout=15)
                resultats.append("Telegram envoyé")
            except Exception:
                logger.warning("Telegram : échec de notification pour %s", role)
                resultats.append("Telegram : échec")
        else:
            resultats.append("Telegram non configuré")

        JournalIncident.objects.create(
            incident=incident, type=JournalIncident.Type.ALERTE,
            role=role, message=f"{role} — " + "; ".join(resultats)
        )
