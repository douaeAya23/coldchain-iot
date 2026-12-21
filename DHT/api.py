import os
from hmac import compare_digest
from rest_framework.permissions import BasePermission
from .models import Dht11
from .serializers import DHT11serialize

from rest_framework.decorators import api_view
from rest_framework import generics
from rest_framework.response import Response

from rest_framework.decorators import permission_classes
from rest_framework.permissions import IsAuthenticated
from django.db import transaction
from .services import traiter_mesure


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def Dlist(request):
    all_data = Dht11.objects.order_by("date", "pk")
    data = DHT11serialize(all_data, many=True).data
    return Response({"data": data})

class ColdChainWebhookPermission(BasePermission):

    def has_permission(self, request, view):
        # Autoriser les utilisateurs disposant
        # de la permission d'ajouter des mesures
        if request.user.is_authenticated:
            permission = f"{Dht11._meta.app_label}.add_dht11"

            if request.user.has_perm(permission):
                return True

        # Vérifier la clé secrète du webhook EMQX
        expected_key = os.environ.get(
            "COLDCHAIN_WEBHOOK_KEY", ""
        )

        received_key = request.headers.get(
            "X-ColdChain-Key", ""
        )

        return bool(expected_key) and compare_digest(
            expected_key.encode("utf-8"),
            received_key.encode("utf-8")
        )

class Dhtviews(generics.CreateAPIView):
    queryset = Dht11.objects.all()
    serializer_class = DHT11serialize
    permission_classes = [ColdChainWebhookPermission]

    def perform_create(self, serializer):
        # Enregistrer les données dans SQLite
        with transaction.atomic():
            data = serializer.save()
            traiter_mesure(data)
