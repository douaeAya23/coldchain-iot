
from .models import Dht11
from .serializers import DHT11serialize

from rest_framework.decorators import api_view
from rest_framework import generics
from rest_framework.response import Response

from django.core.mail import send_mail
from django.conf import settings

import telebot
from rest_framework.decorators import permission_classes
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from .services import traiter_mesure


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def Dlist(request):
    all_data = Dht11.objects.all()
    data = DHT11serialize(all_data, many=True).data
    return Response({"data": data})


class Dhtviews(generics.CreateAPIView):
    queryset = Dht11.objects.all()
    serializer_class = DHT11serialize

    def perform_create(self, serializer):
        # Enregistrer les donnees dans SQLite
        with transaction.atomic():
            data = serializer.save()
            traiter_mesure(data)

        temperature = data.temperature

        # Envoyer les alertes si T > 25 degres
        if temperature is not None and temperature > 25:
            message = (
                f"Alerte Cold Chain ! "
                f"Temperature = {temperature} °C"
            )

            # Notification Gmail
            send_mail(
                subject="Alerte Temperature Cold Chain",
                message=message,
                from_email=settings.GMAIL_USER,
                recipient_list=[settings.ALERT_EMAIL],
                fail_silently=False
            )

            # Notification Telegram
            bot = telebot.TeleBot(settings.TELEGRAM_TOKEN)
            bot.send_message(
                settings.TELEGRAM_CHAT_ID,
                message
            )
